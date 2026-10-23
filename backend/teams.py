"""Team membership and ownership, separate from instance administration."""

from typing import Literal, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, delete, update
from sqlalchemy.orm import Session
from backend.models import Space, Member, User, Access, Library, Request
from backend.auth_models import OneTimeToken
from backend.auth import current, new_link
from backend.permissions import db, member, event

router = APIRouter()


def owner(s, u, space_id):
    # Serialize membership mutations and invitation acceptance on the same space.
    space = s.scalar(select(Space).where(Space.id == space_id).with_for_update())
    if (
        not space
        or space.kind != "enterprise"
        or member(s, u, space_id).role != "owner"
    ):
        raise HTTPException(403, "只有团队所有者可以执行此操作")
    return space


class TeamInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)


@router.post("/api/spaces")
def create_team(p: TeamInput, u=Depends(current), s: Session = Depends(db)):
    if not p.name.strip():
        raise HTTPException(422, "团队名称不能为空")
    space = Space(name=p.name.strip(), kind="enterprise")
    s.add(space)
    s.flush()
    s.add(Member(space_id=space.id, user_id=u.id, role="owner"))
    event(s, u, space.id, "创建团队")
    s.commit()
    return {"id": space.id}


class InviteInput(BaseModel):
    role: Literal["admin", "reader"] = "reader"
    claim_user_id: Optional[int] = None


@router.post("/api/spaces/{space_id}/invitations")
def invite(space_id: int, p: InviteInput, u=Depends(current), s: Session = Depends(db)):
    owner(s, u, space_id)
    if p.claim_user_id:
        target = s.get(User, p.claim_user_id)
        membership = s.scalar(
            select(Member).where(
                Member.user_id == p.claim_user_id, Member.space_id == space_id
            )
        )
        if (
            not target
            or target.username
            or not membership
            or membership.role == "owner"
        ):
            raise HTTPException(400, "仅能邀请认领当前团队中尚未转换的旧账号")
        # Preserve the legacy membership role; invitation cannot silently elevate it.
        p.role = membership.role
    result = new_link(
        s, "invite", space_id=space_id, role=p.role, user_id=p.claim_user_id
    )
    event(s, u, space_id, "创建成员邀请")
    s.commit()
    return result


@router.get("/api/spaces/{space_id}/invitations")
def invitations(space_id: int, u=Depends(current), s: Session = Depends(db)):
    owner(s, u, space_id)
    return [
        dict(
            id=x.id,
            role=x.role,
            expires=x.expires.isoformat() + "Z",
            status="revoked"
            if x.revoked
            else "used"
            if x.consumed
            else "expired"
            if x.expires <= datetime.utcnow()
            else "pending",
        )
        for x in s.scalars(
            select(OneTimeToken)
            .where(OneTimeToken.space_id == space_id, OneTimeToken.kind == "invite")
            .order_by(OneTimeToken.expires.desc())
        )
    ]


@router.delete("/api/spaces/{space_id}/invitations/{link_id}")
def revoke_invite(
    space_id: int, link_id: str, u=Depends(current), s: Session = Depends(db)
):
    owner(s, u, space_id)
    link = s.scalar(
        select(OneTimeToken).where(OneTimeToken.id == link_id).with_for_update()
    )
    if not link or link.space_id != space_id or link.kind != "invite":
        raise HTTPException(404, "邀请不存在")
    link.revoked = True
    event(s, u, space_id, "撤销成员邀请")
    s.commit()
    return {"ok": True}


class RoleInput(BaseModel):
    role: Literal["admin", "reader"]


@router.patch("/api/spaces/{space_id}/members/{user_id}/role")
def set_role(
    space_id: int,
    user_id: int,
    p: RoleInput,
    u=Depends(current),
    s: Session = Depends(db),
):
    owner(s, u, space_id)
    target = s.scalar(
        select(Member).where(Member.user_id == user_id, Member.space_id == space_id)
    )
    if not target or target.role == "owner":
        raise HTTPException(409, "请使用转让所有权来修改所有者")
    target.role = p.role
    event(s, u, space_id, "修改成员角色")
    s.commit()
    return {"ok": True}


@router.post("/api/spaces/{space_id}/owner/{user_id}")
def transfer(space_id: int, user_id: int, u=Depends(current), s: Session = Depends(db)):
    owner(s, u, space_id)
    old = member(s, u, space_id)
    target = s.scalar(
        select(Member).where(Member.user_id == user_id, Member.space_id == space_id)
    )
    recipient = s.scalar(select(User).where(User.id == user_id).with_for_update())
    if not target or not recipient.active or not recipient.username or user_id == u.id:
        raise HTTPException(409, "请选择已经激活的其他团队成员")
    old.role = "admin"
    target.role = "owner"
    # Outstanding invitations authorized by the previous owner no longer remain valid.
    s.execute(
        update(OneTimeToken)
        .where(
            OneTimeToken.space_id == space_id,
            OneTimeToken.kind == "invite",
            OneTimeToken.consumed.is_(False),
        )
        .values(revoked=True)
    )
    event(s, u, space_id, "转让团队所有权")
    s.commit()
    return {"ok": True}


@router.delete("/api/spaces/{space_id}/members/{user_id}")
def remove_member(
    space_id: int, user_id: int, u=Depends(current), s: Session = Depends(db)
):
    owner(s, u, space_id)
    target = s.scalar(
        select(Member).where(Member.user_id == user_id, Member.space_id == space_id)
    )
    if not target:
        raise HTTPException(404, "成员不存在")
    if target.role == "owner":
        raise HTTPException(409, "不能移除所有者，请先转让所有权")
    ids = select(Library.id).where(Library.space_id == space_id)
    from backend.models import Document

    docs = select(Document.id).where(Document.library_id.in_(ids))
    s.execute(
        delete(Access).where(Access.user_id == user_id, Access.library_id.in_(ids))
    )
    s.execute(
        update(Request)
        .where(
            Request.user_id == user_id,
            Request.document_id.in_(docs),
            Request.status.in_(["approved", "pending"]),
        )
        .values(status="revoked")
    )
    s.execute(
        update(OneTimeToken)
        .where(OneTimeToken.space_id == space_id, OneTimeToken.user_id == user_id)
        .values(revoked=True)
    )
    s.delete(target)
    event(s, u, space_id, "移除团队成员")
    s.commit()
    return {"ok": True}
