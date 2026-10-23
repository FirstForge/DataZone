from __future__ import annotations
from pathlib import Path
from urllib.parse import urlparse
import socket, ipaddress
import httpx
from bs4 import BeautifulSoup
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.models import Document, Job, Request, User
from backend.permissions import (
    allowed,
    can_download,
    db,
    doc,
    event,
    library,
    member,
    publicdoc,
    uid,
)
from backend.auth import current
from backend.config import settings as config

router = APIRouter()


class TextInput(BaseModel):
    library_id: int
    title: str = Field(min_length=1, max_length=240)
    content: str = Field(min_length=1, max_length=200000)
    source_url: str = ""


def add_document(s, u, lib, title, content, kind, url="", raw=None):
    l = library(s, u, lib)
    m = member(s, u, l.space_id)
    state = "queued" if m.role in ("admin", "owner") else "pending"
    d = Document(
        id=uid(),
        library_id=lib,
        uploader_id=u.id,
        title=title,
        content=content,
        source_url=url,
        kind=kind,
        status=state,
        filename=title if raw else "",
        storage_key=uid() if raw else "",
    )
    s.add(d)
    s.flush()
    if raw is not None:
        folder = config.upload_dir
        folder.mkdir(parents=True, exist_ok=True)
        (folder / d.storage_key).write_bytes(raw)
    if state == "queued":
        s.add(Job(id=uid(), document_id=d.id))
    event(s, u, l.space_id, "导入资料：" + title)
    s.commit()
    return publicdoc(s, u, d)


@router.post("/api/documents/text")
def text_upload(p: TextInput, u=Depends(current), s: Session = Depends(db)):
    return add_document(s, u, p.library_id, p.title, p.content, "文字")


@router.post("/api/documents/file")
def file_upload(
    library_id: int = Form(...),
    file: UploadFile = File(...),
    u=Depends(current),
    s: Session = Depends(db),
):
    library(s, u, library_id)
    data = file.file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "首版单个文件上限为 10 MB")
    name = (file.filename or "未命名资料")[:240]
    ext = Path(name).suffix.lower()
    try:
        if ext == ".pdf":
            import io
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            content = "\n\n".join(
                f"第 {i + 1} 页\n" + (p.extract_text() or "")
                for i, p in enumerate(reader.pages)
            )
        elif ext in [".txt", ".md", ".csv", ".json"]:
            content = data.decode("utf-8-sig")
        else:
            raise HTTPException(
                415,
                "首版支持 TXT、Markdown、CSV、JSON 和文字型 PDF；音视频与 Office 解析尚未启用",
            )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "无法读取文件，请确认格式或转换为 UTF-8 文本")
    if not content.strip():
        raise HTTPException(422, "未读取到文字；扫描 PDF 需要 OCR，首版尚未启用")
    return add_document(
        s,
        u,
        library_id,
        name,
        content[:200000],
        "PDF" if ext == ".pdf" else "文件",
        raw=data,
    )


class WebInput(BaseModel):
    library_id: int
    url: str = Field(max_length=2000)


@router.post("/api/documents/web")
def web_upload(p: WebInput, u=Depends(current), s: Session = Depends(db)):
    library(s, u, p.library_id)
    parsed = urlparse(p.url)
    if (
        parsed.scheme != "https"
        or parsed.username
        or parsed.port not in [None, 443]
        or not parsed.hostname
    ):
        raise HTTPException(400, "请输入标准 HTTPS 公开网页链接")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
        ips = list(dict.fromkeys(x[4][0] for x in addresses))
        # Some local VPNs synthesize 198.18/15 addresses. Resolve the public name
        # independently, then pin the outbound connection to that validated IP.
        benchmark = ipaddress.ip_network("198.18.0.0/15")
        if ips and all(ipaddress.ip_address(ip) in benchmark for ip in ips):
            result = httpx.get(
                "https://dns.google/resolve",
                params={
                    "name": parsed.hostname,
                    "type": "A",
                    "edns_client_subnet": "0.0.0.0/0",
                },
                timeout=10,
            )
            result.raise_for_status()
            ips = [
                r["data"] for r in result.json().get("Answer", []) if r.get("type") == 1
            ]
        if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
            raise HTTPException(422, "仅能导入公开网络网页，不能读取本机或企业内网地址")
        ip = ips[0]
        url = p.url.replace(parsed.netloc, ("[" + ip + "]") if ":" in ip else ip, 1)
        with httpx.Client(
            timeout=15, follow_redirects=False, trust_env=False
        ) as client:
            with client.stream(
                "GET",
                url,
                headers={"Host": parsed.hostname},
                extensions={"sni_hostname": parsed.hostname},
            ) as res:
                if res.status_code != 200:
                    raise HTTPException(
                        422, "网页未能读取；请使用最终页面链接或粘贴正文"
                    )
                if "text/html" not in res.headers.get("content-type", ""):
                    raise HTTPException(415, "仅支持 HTML 网页，请直接上传文件")
                data = b""
                for chunk in res.iter_bytes():
                    data += chunk
                    if len(data) > 2 * 1024 * 1024:
                        raise HTTPException(413, "网页过大，请粘贴需要的内容")
        soup = BeautifulSoup(data, "html.parser")
        title = (soup.title.get_text() if soup.title else parsed.hostname)[:240]
        for el in soup(["script", "style", "nav", "footer", "header"]):
            el.decompose()
        content = "\n".join(
            x.strip()
            for x in (soup.find("main") or soup).get_text("\n").splitlines()
            if x.strip()
        )[:100000]
        if not content:
            raise HTTPException(422, "网页没有可读取的正文")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "无法读取该公开网页，可改用粘贴文字")
    return add_document(s, u, p.library_id, title, content, "网页", p.url)


@router.get("/api/documents/{id}")
def get_document(id: str, u=Depends(current), s: Session = Depends(db)):
    d = doc(s, u, id)
    return {**publicdoc(s, u, d), "content": d.content}


@router.get("/api/documents/{id}/download")
def download(id: str, u=Depends(current), s: Session = Depends(db)):
    d = doc(s, u, id, True)
    if not can_download(s, u, d):
        raise HTTPException(403, "需要申请下载权限")
    if d.storage_key:
        path = config.upload_dir / d.storage_key
        if not path.is_file():
            raise HTTPException(404, "原文件暂不可用")
        return FileResponse(path, filename=d.filename)
    return Response(d.content, media_type="text/plain; charset=utf-8")


class Decision(BaseModel):
    approve: bool


@router.post("/api/documents/{id}/review")
def review(id: str, p: Decision, u=Depends(current), s: Session = Depends(db)):
    d = s.scalar(select(Document).where(Document.id == id).with_for_update())
    if not d:
        raise HTTPException(404, "资料不存在")
    l = library(s, u, d.library_id)
    if member(s, u, l.space_id).role not in ("admin", "owner"):
        raise HTTPException(403, "只有管理员可以审核")
    if d.status != "pending":
        raise HTTPException(409, "资料已经审核过了")
    d.status = "queued" if p.approve else "rejected"
    if p.approve:
        s.add(Job(id=uid(), document_id=d.id))
    event(s, u, l.space_id, ("通过" if p.approve else "拒绝") + "资料：" + d.title)
    s.commit()
    return {"ok": True}


@router.post("/api/documents/{id}/retry")
def retry(id: str, u=Depends(current), s: Session = Depends(db)):
    d = doc(s, u, id)
    if d.status != "failed":
        raise HTTPException(409, "当前资料无需重试")
    d.status = "queued"
    d.error = ""
    s.add(Job(id=uid(), document_id=id))
    s.commit()
    return {"ok": True}


class RequestInput(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


@router.post("/api/documents/{id}/request")
def request_use(id: str, p: RequestInput, u=Depends(current), s: Session = Depends(db)):
    doc(s, u, id, True)
    s.scalar(select(Document.id).where(Document.id == id).with_for_update())
    existing = s.scalar(
        select(Request).where(
            Request.document_id == id,
            Request.user_id == u.id,
            Request.status.in_(["pending", "approved"]),
        )
    )
    if existing:
        return {"id": existing.id, "status": existing.status}
    r = Request(id=uid(), document_id=id, user_id=u.id, reason=p.reason)
    s.add(r)
    s.commit()
    return {"id": r.id, "status": r.status}


@router.get("/api/spaces/{space_id}/requests")
def requests(space_id: int, u=Depends(current), s: Session = Depends(db)):
    m = member(s, u, space_id)
    ids = [l.id for l in allowed(s, u, space_id)]
    result = []
    for r in s.scalars(select(Request)):
        d = s.get(Document, r.document_id)
        if (
            d
            and d.library_id in ids
            and (m.role in ("admin", "owner") or r.user_id == u.id)
        ):
            result.append(
                {
                    "id": r.id,
                    "title": d.title,
                    "user": s.get(User, r.user_id).name,
                    "reason": r.reason,
                    "status": r.status,
                }
            )
    return result


@router.post("/api/requests/{id}/review")
def review_request(id: str, p: Decision, u=Depends(current), s: Session = Depends(db)):
    r = s.scalar(select(Request).where(Request.id == id).with_for_update())
    if not r:
        raise HTTPException(404, "申请不存在")
    d = s.get(Document, r.document_id)
    l = library(s, u, d.library_id)
    if member(s, u, l.space_id).role not in ("admin", "owner"):
        raise HTTPException(403, "只有管理员可以审核")
    if r.status != "pending":
        raise HTTPException(409, "此申请已经处理")
    if p.approve:
        recipient = s.get(User, r.user_id)
        library(s, recipient, d.library_id)
    r.status = "approved" if p.approve else "rejected"
    event(s, u, l.space_id, "处理资料使用申请：" + d.title)
    s.commit()
    return {"ok": True}
