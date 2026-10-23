"""Shared authorization rules for every transport and business route."""

import secrets
from fastapi import HTTPException
from sqlalchemy import select
from backend.db import DB
from backend.models import Access, Audit, Document, Library, Member, Request, User


def uid():
    return secrets.token_hex(16)


def db():
    with DB() as s:
        yield s


def member(s, u, space):
    m = s.scalar(select(Member).where(Member.user_id == u.id, Member.space_id == space))
    if not m:
        raise HTTPException(403, "没有此空间的访问权限")
    return m


def allowed(s, u, space):
    m = member(s, u, space)
    libs = s.scalars(select(Library).where(Library.space_id == space)).all()
    if m.role in ("admin", "owner"):
        return libs
    ids = set(s.scalars(select(Access.library_id).where(Access.user_id == u.id)))
    return [l for l in libs if l.id in ids]


def library(s, u, id):
    l = s.get(Library, id)
    if not l or id not in [x.id for x in allowed(s, u, l.space_id)]:
        raise HTTPException(403, "没有此知识库的访问权限")
    return l


def doc(s, u, id, ready=False):
    d = s.get(Document, id)
    if not d:
        raise HTTPException(404, "资料不存在")
    l = library(s, u, d.library_id)
    m = member(s, u, l.space_id)
    if (
        d.status != "ready"
        and m.role not in ("admin", "owner")
        and d.uploader_id != u.id
    ):
        raise HTTPException(403, "资料尚未公开")
    if ready and d.status != "ready":
        raise HTTPException(409, "资料尚未完成整理")
    return d


def can_download(s, u, d):
    l = library(s, u, d.library_id)
    if member(s, u, l.space_id).role in ("admin", "owner"):
        return True
    a = s.scalar(
        select(Access).where(Access.library_id == l.id, Access.user_id == u.id)
    )
    grant = s.scalar(
        select(Request).where(
            Request.document_id == d.id,
            Request.user_id == u.id,
            Request.status == "approved",
        )
    )
    return bool((a and a.download) or grant)


def event(s, u, space, action):
    s.add(Audit(id=uid(), actor_id=u.id, space_id=space, action=action))


def publicdoc(s, u, d):
    return dict(
        id=d.id,
        title=d.title,
        has_original=bool(d.storage_key),
        library_id=d.library_id,
        status=d.status,
        kind=d.kind,
        source_url=d.source_url,
        created=d.created.isoformat(),
        error=d.error,
        can_download=can_download(s, u, d),
        uploader=s.get(User, d.uploader_id).name,
        characters=len(d.content),
    )
