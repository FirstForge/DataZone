from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, delete, update
from sqlalchemy.orm import Session
from backend.models import Access, Document, Member, Request, User
from backend.permissions import allowed, db, event, library, member
from backend.auth import current

router = APIRouter()


@router.get("/api/spaces/{space_id}/members")
def members(space_id: int, u=Depends(current), s: Session = Depends(db)):
    if member(s, u, space_id).role not in ("admin", "owner"):
        raise HTTPException(403, "仅管理员可管理成员")
    libs = allowed(s, u, space_id)
    return [
        {
            "id": m.user_id,
            "name": s.get(User, m.user_id).name,
            "username": s.get(User, m.user_id).username,
            "active": s.get(User, m.user_id).active,
            "role": m.role,
            "access": [
                {"library_id": a.library_id, "download": a.download}
                for a in s.scalars(
                    select(Access).where(
                        Access.user_id == m.user_id,
                        Access.library_id.in_([l.id for l in libs]),
                    )
                )
            ],
        }
        for m in s.scalars(select(Member).where(Member.space_id == space_id))
    ]


class AccessInput(BaseModel):
    read: bool
    download: bool = False


@router.patch("/api/libraries/{library_id}/members/{user_id}")
def change_access(
    library_id: int,
    user_id: int,
    p: AccessInput,
    u=Depends(current),
    s: Session = Depends(db),
):
    l = library(s, u, library_id)
    if member(s, u, l.space_id).role not in ("admin", "owner"):
        raise HTTPException(403, "仅管理员可修改权限")
    target = s.scalar(
        select(Member).where(Member.space_id == l.space_id, Member.user_id == user_id)
    )
    if not target or target.role in ("admin", "owner"):
        raise HTTPException(400, "管理员权限不能在这里修改")
    s.execute(
        delete(Access).where(Access.library_id == library_id, Access.user_id == user_id)
    )
    if not p.read:
        doc_ids = select(Document.id).where(Document.library_id == library_id)
        s.execute(
            update(Request)
            .where(
                Request.document_id.in_(doc_ids),
                Request.user_id == user_id,
                Request.status.in_(["approved", "pending"]),
            )
            .values(status="revoked")
        )
    if p.read:
        s.add(Access(library_id=library_id, user_id=user_id, download=p.download))
    event(s, u, l.space_id, "更新知识库成员权限：" + l.name)
    s.commit()
    return {"ok": True}
