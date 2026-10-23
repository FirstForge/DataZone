from __future__ import annotations
from typing import Optional, Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.models import Audit, User
from backend.permissions import db, member
from backend.auth import current

router = APIRouter()


class SettingsInput(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    theme: Optional[Literal["dark", "light", "system"]] = None
    notifications: Optional[bool] = None
    send_shortcut: Optional[Literal["enter", "mod_enter"]] = None
    default_scope: Optional[Literal["current", "global"]] = None
    restore_session: Optional[bool] = None


@router.patch("/api/settings")
def settings(p: SettingsInput, u=Depends(current), s: Session = Depends(db)):
    user = s.scalar(select(User).where(User.id == u.id).with_for_update())
    changes = p.model_dump(exclude_none=True)
    if "name" in changes:
        name = changes.pop("name").strip()
        if not name:
            raise HTTPException(422, "显示名称不能为空")
        user.name = name
    user.settings = {**(user.settings or {}), **changes}
    s.commit()
    return {"ok": True}


@router.get("/api/spaces/{space_id}/audit")
def audit(space_id: int, u=Depends(current), s: Session = Depends(db)):
    if member(s, u, space_id).role not in ("admin", "owner"):
        raise HTTPException(403, "仅管理员可查看日志")
    return [
        {
            "id": a.id,
            "action": a.action,
            "name": s.get(User, a.actor_id).name,
            "created": a.created.isoformat(),
        }
        for a in s.scalars(
            select(Audit)
            .where(Audit.space_id == space_id)
            .order_by(Audit.created.desc())
            .limit(100)
        )
    ]
