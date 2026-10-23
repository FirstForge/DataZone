"""Space-owned search, explicit opt-in, query-only outbound payloads."""

from typing import Literal, Optional
from urllib.parse import urlsplit
import ipaddress
from pydantic import BaseModel, Field, SecretStr, model_validator
from sqlalchemy import ForeignKey, JSON, String, select
from sqlalchemy.orm import Mapped, mapped_column
from fastapi import HTTPException, Depends
from bs4 import BeautifulSoup
from backend.db import Base
from backend.llm import Connection, ModelError, request_json
from backend import secret_store


class SearchProfile(Base):
    __tablename__ = "search_profiles"
    space_id: Mapped[int] = mapped_column(ForeignKey("spaces.id"), primary_key=True)
    config: Mapped[dict] = mapped_column(JSON)
    secret_ref: Mapped[str] = mapped_column(String(64), default="")


class SearchConfig(BaseModel):
    provider: Literal["tavily", "brave", "searxng"] = "tavily"
    base_url: str = "https://api.tavily.com"
    enabled: bool = False
    allow_readers: bool = False
    allow_private: bool = False

    @model_validator(mode="after")
    def validate_endpoint(self):
        expected = {
            "tavily": "https://api.tavily.com",
            "brave": "https://api.search.brave.com",
        }
        if self.provider in expected:
            self.base_url = expected[self.provider]
            self.allow_private = False
        else:
            self.base_url = Connection(
                name="搜索服务",
                base_url=self.base_url,
                auth="none",
                allow_private=self.allow_private,
            ).base_url
        return self


class SearchDraft(BaseModel):
    config: SearchConfig
    api_key: Optional[SecretStr] = Field(default=None, max_length=4096)


def status(s, u, space_id):
    from backend.permissions import member

    admin = member(s, u, space_id).role in ("admin", "owner")
    p = s.get(SearchProfile, space_id)
    config = SearchConfig(**p.config) if p else SearchConfig()
    configured = bool(p and (config.provider == "searxng" or p.secret_ref))
    return {
        "configured": configured,
        "enabled": configured and config.enabled,
        "allowed": admin or config.allow_readers,
        "can_manage": admin,
        "provider": config.provider,
        "has_key": bool(p and p.secret_ref),
        "config": config.model_dump() if admin else None,
    }


def clean_results(rows):
    output = []
    seen = set()
    for row in rows:
        url = row.get("url", "")
        if not isinstance(url, str) or len(url) > 4096 or any(ord(c) < 32 for c in url):
            continue
        try:
            parsed = urlsplit(url)
        except ValueError:
            continue
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.hostname in ["localhost"]
            or parsed.hostname.endswith(".local")
        ):
            continue
        try:
            if not ipaddress.ip_address(parsed.hostname).is_global:
                continue
        except ValueError:
            pass
        if url in seen:
            continue
        seen.add(url)
        content = BeautifulSoup(
            str(row.get("content") or row.get("description") or ""), "html.parser"
        ).get_text(" ", strip=True)[:1800]
        if not content:
            continue
        output.append(
            {
                "title": str(row.get("title") or parsed.hostname)[:240],
                "url": url,
                "content": content,
            }
        )
        if len(output) >= 5:
            break
    return output


def search_web(config, key, query, transport=None):
    """Only user's explicit query, never internal document text or chat history."""
    headers = {"Accept": "application/json"}
    if config.provider == "tavily":
        if not key:
            raise ModelError("请配置 Tavily 搜索密钥")
        headers["Authorization"] = "Bearer " + key
        data = request_json(
            "POST",
            config.base_url + "/search",
            headers,
            {
                "query": query[:600],
                "max_results": 5,
                "search_depth": "basic",
                "include_answer": False,
                "include_raw_content": False,
            },
            timeout=25,
            transport=transport,
        )
        if not isinstance(data, dict):
            raise ModelError("搜索服务返回格式不正确")
        rows = data.get("results", [])
    elif config.provider == "brave":
        if not key:
            raise ModelError("请配置 Brave 搜索密钥")
        headers["X-Subscription-Token"] = key
        data = request_json(
            "GET",
            config.base_url + "/res/v1/web/search",
            headers,
            params={"q": query[:600], "count": 5},
            timeout=25,
            transport=transport,
        )
        if not isinstance(data, dict):
            raise ModelError("搜索服务返回格式不正确")
        rows = data.get("web", {}).get("results", [])
    else:
        data = request_json(
            "GET",
            config.base_url + "/search",
            headers,
            params={"q": query[:600], "format": "json"},
            allow_private=config.allow_private,
            timeout=25,
            transport=transport,
        )
        if not isinstance(data, dict):
            raise ModelError("搜索服务返回格式不正确")
        rows = data.get("results", [])
    if not isinstance(rows, list):
        raise ModelError("搜索服务返回格式不正确")
    return clean_results([r for r in rows if isinstance(r, dict)])


def run_search(s, u, space_id, query):
    st = status(s, u, space_id)
    if not st["allowed"]:
        raise HTTPException(403, "管理员尚未允许查阅员使用联网搜索")
    if not st["enabled"]:
        raise HTTPException(409, "联网搜索尚未配置或已停用，请在设置 → 联网搜索中配置")
    p = s.get(SearchProfile, space_id)
    try:
        return search_web(
            SearchConfig(**p.config), secret_store.get(p.secret_ref), query
        )
    except (ModelError, secret_store.SecretError) as e:
        raise HTTPException(
            502,
            "联网搜索失败："
            + str(e).replace("模型", "搜索")
            + "；本次未生成回答，请重试或关闭联网",
        ) from None


def install_search_routes(app):
    from backend.models import Space
    from backend.permissions import db, member, uid
    from backend.auth import current

    @app.get("/api/spaces/{space_id}/search-settings")
    def settings(space_id: int, u=Depends(current), s=Depends(db)):
        return status(s, u, space_id)

    @app.put("/api/spaces/{space_id}/search-settings")
    def save(space_id: int, draft: SearchDraft, u=Depends(current), s=Depends(db)):
        if member(s, u, space_id).role not in ("admin", "owner"):
            raise HTTPException(403, "仅管理员可配置搜索服务")
        s.scalar(select(Space).where(Space.id == space_id).with_for_update())
        p = s.get(SearchProfile, space_id)
        previous = p.secret_ref if p else ""
        key = draft.api_key.get_secret_value().strip() if draft.api_key else ""
        if any(ch in key for ch in ["\r", "\n", "\x00"]):
            raise HTTPException(422, "密钥不能包含控制字符")
        changed = not p or any(
            p.config.get(k) != draft.config.model_dump().get(k)
            for k in ["provider", "base_url"]
        )
        ref = previous
        if draft.config.provider == "searxng":
            ref = ""
        elif key:
            ref = uid()
            try:
                secret_store.put(ref, key)
            except secret_store.SecretError as e:
                raise HTTPException(503, str(e)) from None
        elif changed or not ref:
            if draft.config.enabled:
                raise HTTPException(422, "启用此搜索服务前请填写对应的 API 密钥")
            ref = ""
        p = p or SearchProfile(space_id=space_id, config={}, secret_ref="")
        p.config = draft.config.model_dump()
        p.secret_ref = ref
        try:
            s.add(p)
            s.commit()
        except Exception:
            s.rollback()
            if ref and ref != previous:
                secret_store.remove(ref)
            raise
        if previous and previous != ref:
            try:
                secret_store.remove(previous)
            except secret_store.SecretError:
                pass
        return status(s, u, space_id)
