from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, or_
from sqlalchemy.orm import Session
from backend.db import engine
from backend.models import Chat, Document, Library, Member, Space
from backend.permissions import allowed, db, event, member, publicdoc
from backend.auth import current
from backend.graph import graph
from backend.config import settings as config
from backend.model_config import (
    model_summary,
)
from backend.routes.chats import chat_summary

router = APIRouter()


@router.get("/api/health")
def health():
    with engine.connect() as c:
        c.exec_driver_sql("SELECT 1")
    graph.verify_connectivity()
    return {
        "mysql": "connected",
        "neo4j": "connected",
        "mode": config.mode,
        "model_protocols": 6,
    }


@router.get("/api/bootstrap")
def bootstrap(u=Depends(current), s: Session = Depends(db)):
    ms = s.scalars(select(Member).where(Member.user_id == u.id)).all()
    return {
        "user": {
            "id": u.id,
            "name": u.name,
            "plan": u.plan,
            "instance_admin": u.instance_admin,
            "username": u.username,
            "settings": u.settings,
        },
        "spaces": [
            {
                "id": m.space_id,
                "name": s.get(Space, m.space_id).name,
                "kind": s.get(Space, m.space_id).kind,
                "role": m.role,
            }
            for m in ms
        ],
        "demo": config.demo,
        "model_configured": any(model_summary(s, m.space_id)["configured"] for m in ms),
    }


@router.get("/api/spaces/{space_id}/overview")
def overview(space_id: int, u=Depends(current), s: Session = Depends(db)):
    libs = allowed(s, u, space_id)
    ids = [l.id for l in libs]
    m = member(s, u, space_id)
    ds = s.scalars(select(Document).where(Document.library_id.in_(ids))).all()
    visible = [
        d
        for d in ds
        if d.status == "ready" or d.uploader_id == u.id or m.role in ("admin", "owner")
    ]
    chats = s.scalars(
        select(Chat)
        .where(
            Chat.space_id == space_id,
            Chat.user_id == u.id,
            Chat.archived.is_(False),
            or_(Chat.library_id.is_(None), Chat.library_id.in_(ids)),
        )
        .order_by(Chat.pinned.desc(), Chat.created.desc(), Chat.id)
    ).all()
    return {
        "libraries": [
            {
                "id": l.id,
                "name": l.name,
                "description": l.description,
                "count": sum(
                    d.library_id == l.id and d.status == "ready" for d in visible
                ),
            }
            for l in libs
        ],
        "documents": [publicdoc(s, u, d) for d in visible],
        "chats": [chat_summary(c) for c in chats],
        "pending": sum(d.status == "pending" for d in visible),
        "model": model_summary(s, space_id),
    }


class LibraryInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = ""


@router.post("/api/spaces/{space_id}/libraries")
def create_library(
    space_id: int, p: LibraryInput, u=Depends(current), s: Session = Depends(db)
):
    if member(s, u, space_id).role not in ("admin", "owner"):
        raise HTTPException(403, "只有管理员可以创建知识库")
    l = Library(space_id=space_id, name=p.name, description=p.description[:300])
    s.add(l)
    event(s, u, space_id, "创建知识库：" + p.name)
    s.commit()
    return {"id": l.id}
