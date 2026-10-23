"""Space-owned model configurations. Credentials live in the OS credential store."""

import os
import logging
from typing import Optional
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field, SecretStr, field_validator
from sqlalchemy import ForeignKey, String, JSON, select
from sqlalchemy.orm import Mapped, mapped_column, Session
from backend.db import Base
from backend.llm import (
    Connection,
    ModelError,
    PRESETS,
    PROTOCOLS,
    generate,
    list_models,
)
from backend import secret_store

log = logging.getLogger("datazone.models")


class ModelProfile(Base):
    __tablename__ = "model_profiles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    space_id: Mapped[int] = mapped_column(ForeignKey("spaces.id"), index=True)
    config: Mapped[dict] = mapped_column(JSON)
    models: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    secret_ref: Mapped[str] = mapped_column(String(64), default="")


class ModelSelection(Base):
    __tablename__ = "model_selections"
    space_id: Mapped[int] = mapped_column(ForeignKey("spaces.id"), primary_key=True)
    profile_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("model_profiles.id"), nullable=True
    )


def active_connection(s, space_id):
    selection = s.get(ModelSelection, space_id)
    profile = (
        s.get(ModelProfile, selection.profile_id)
        if selection and selection.profile_id
        else None
    )
    if not profile:
        return None
    if profile.space_id != space_id:
        raise ModelError("模型配置的空间归属不一致，请联系管理员")
    return profile


def model_summary(s, space_id):
    p = active_connection(s, space_id)
    if not p:
        return {
            "configured": False,
            "id": None,
            "name": "未配置模型",
            "model": "",
            "label": "未配置模型",
        }
    c = Connection(**p.config)
    return {
        "configured": True,
        "id": p.id,
        "name": c.name,
        "model": c.model,
        "label": c.model,
        "protocol": c.protocol,
    }


def manage(s, u, space_id):
    from backend.permissions import member

    if member(s, u, space_id).role not in ("admin", "owner"):
        raise HTTPException(403, "只有空间管理员可以管理模型接口")


def profile_in_space(s, space_id, id):
    p = s.get(ModelProfile, id)
    if not p or p.space_id != space_id:
        raise HTTPException(404, "模型连接不存在")
    return p


def safe_profile(p):
    return {
        "id": p.id,
        "config": p.config,
        "has_key": bool(p.secret_ref),
        "models": p.models or [],
    }


class Draft(BaseModel):
    id: Optional[str] = None
    config: Connection
    api_key: Optional[SecretStr] = Field(default=None, max_length=4096)
    models: Optional[list[str]] = Field(default=None, max_length=2000)

    @field_validator("models")
    @classmethod
    def valid_models(cls, values):
        if values is not None and any(
            not v.strip() or len(v) > 240 or any(ord(c) < 32 for c in v) for v in values
        ):
            raise ValueError("模型 ID 不能为空或包含控制字符，最长 240 字符")
        return list(dict.fromkeys(values)) if values is not None else None


def draft_secret(s, space_id, draft):
    supplied = draft.api_key.get_secret_value().strip() if draft.api_key else ""
    if any(c in supplied for c in ["\r", "\n", "\x00"]):
        raise HTTPException(422, "API 密钥不能包含换行或控制字符")
    existing = profile_in_space(s, space_id, draft.id) if draft.id else None
    if supplied:
        return existing, supplied
    if draft.config.auth == "none":
        return existing, ""
    if existing and existing.secret_ref:
        old = Connection(**existing.config)
        if (old.base_url, old.auth) != (draft.config.base_url, draft.config.auth):
            raise HTTPException(
                422, "基础地址或认证方式改变后，请重新输入该服务的 API 密钥"
            )
        try:
            return existing, secret_store.get(existing.secret_ref)
        except secret_store.SecretError as e:
            raise HTTPException(503, str(e)) from None
    raise HTTPException(422, "请填写此模型服务的 API 密钥")


class SelectModel(BaseModel):
    profile_id: Optional[str] = None


def install_model_routes(app):
    from backend.models import Space
    from backend.permissions import db, member, event, uid
    from backend.auth import current

    @app.get("/api/model-presets")
    def presets(u=Depends(current)):
        return {"providers": PRESETS, "protocols": PROTOCOLS}

    @app.get("/api/spaces/{space_id}/model-settings")
    def settings(space_id: int, u=Depends(current), s: Session = Depends(db)):
        m = member(s, u, space_id)
        return {
            "can_manage": m.role in ("admin", "owner"),
            "active": model_summary(s, space_id),
            "profiles": [
                safe_profile(p)
                for p in s.scalars(
                    select(ModelProfile).where(ModelProfile.space_id == space_id)
                )
            ]
            if m.role in ("admin", "owner")
            else [],
            "legacy_available": bool(os.getenv("LLM_API_KEY")) and m.role in ("admin", "owner"),
        }

    @app.post("/api/spaces/{space_id}/model-profiles")
    def save(space_id: int, draft: Draft, u=Depends(current), s: Session = Depends(db)):
        manage(s, u, space_id)
        if draft.id:
            s.scalar(
                select(ModelProfile)
                .where(ModelProfile.id == draft.id, ModelProfile.space_id == space_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        existing, key = draft_secret(s, space_id, draft)
        if not draft.config.model:
            raise HTTPException(422, "请填写模型 ID 或部署名称")
        # Immutable secret references prevent a failed database update from destroying the old credential.
        old_ref = existing.secret_ref if existing else ""
        new_ref = ""
        if draft.config.auth != "none" and (
            not existing or (draft.api_key and draft.api_key.get_secret_value().strip())
        ):
            new_ref = uid()
            try:
                secret_store.put(new_ref, key)
            except secret_store.SecretError as e:
                raise HTTPException(503, str(e)) from None
        p = existing or ModelProfile(
            id=uid(), space_id=space_id, config={}, secret_ref=""
        )
        same_service = existing and all(
            existing.config.get(k) == draft.config.model_dump().get(k)
            for k in ["base_url", "protocol", "auth"]
        )
        p.models = (
            draft.models
            if draft.models is not None
            else (p.models if same_service else [])
        )
        p.config = draft.config.model_dump()
        p.secret_ref = (new_ref or old_ref) if draft.config.auth != "none" else ""
        try:
            s.add(p)
            event(s, u, space_id, "保存模型连接：" + draft.config.name)
            s.commit()
        except Exception:
            s.rollback()
            if new_ref:
                try:
                    secret_store.remove(new_ref)
                except secret_store.SecretError:
                    log.warning("待清理的模型凭据引用")
            raise
        if old_ref and old_ref != p.secret_ref:
            try:
                secret_store.remove(old_ref)
            except secret_store.SecretError:
                log.warning("旧模型凭据清理失败；配置已更新")
        return safe_profile(p)

    @app.post("/api/spaces/{space_id}/model-profiles/test")
    def test(space_id: int, draft: Draft, u=Depends(current), s: Session = Depends(db)):
        manage(s, u, space_id)
        _, key = draft_secret(s, space_id, draft)
        try:
            result = generate(
                draft.config,
                key,
                "This is an API connectivity test. Reply briefly. Do not call tools.",
                [{"role": "user", "content": "Reply with OK."}],
                testing=True,
            )
        except ModelError as e:
            raise HTTPException(422, str(e)) from None
        return {
            "ok": True,
            "model": result.model,
            "reply": (result.text.replace(key, "[密钥已隐藏]") if key else result.text)[
                :300
            ],
            "usage": result.usage,
        }

    @app.post("/api/spaces/{space_id}/model-profiles/models")
    def models(
        space_id: int, draft: Draft, u=Depends(current), s: Session = Depends(db)
    ):
        manage(s, u, space_id)
        _, key = draft_secret(s, space_id, draft)
        try:
            result = list_models(draft.config, key)
        except ModelError as e:
            raise HTTPException(422, str(e) + "；也可以直接手填模型 ID") from None
        return {"models": result}

    @app.get("/api/spaces/{space_id}/model-choices")
    def choices(space_id: int, u=Depends(current), s: Session = Depends(db)):
        return available_choices(s, u, space_id)

    @app.post("/api/spaces/{space_id}/model-profiles/{id}/models")
    def refresh_models(
        space_id: int, id: str, u=Depends(current), s: Session = Depends(db)
    ):
        manage(s, u, space_id)
        p = profile_in_space(s, space_id, id)
        try:
            models = list_models(Connection(**p.config), secret_store.get(p.secret_ref))
        except (ModelError, secret_store.SecretError) as e:
            raise HTTPException(422, str(e)) from None
        p.models = models[:2000]
        s.commit()
        return available_choices(s, u, space_id)

    @app.post("/api/spaces/{space_id}/model-selection")
    def select_model(
        space_id: int, p: SelectModel, u=Depends(current), s: Session = Depends(db)
    ):
        manage(s, u, space_id)
        s.scalar(select(Space).where(Space.id == space_id).with_for_update())
        profile = profile_in_space(s, space_id, p.profile_id) if p.profile_id else None
        selected = s.get(ModelSelection, space_id)
        if not selected:
            selected = ModelSelection(space_id=space_id, profile_id=None)
            s.add(selected)
        selected.profile_id = p.profile_id
        event(
            s,
            u,
            space_id,
            "选择问答模型：" + (profile.config["name"] if profile else "未配置模型"),
        )
        s.commit()
        return model_summary(s, space_id)

    @app.delete("/api/spaces/{space_id}/model-profiles/{id}")
    def remove(space_id: int, id: str, u=Depends(current), s: Session = Depends(db)):
        manage(s, u, space_id)
        s.scalar(select(Space).where(Space.id == space_id).with_for_update())
        p = profile_in_space(s, space_id, id)
        ref = p.secret_ref
        selected = s.get(ModelSelection, space_id)
        if selected and selected.profile_id == id:
            selected.profile_id = None
            s.flush()
        s.delete(p)
        event(s, u, space_id, "删除模型连接：" + p.config["name"])
        s.commit()
        warning = ""
        if ref:
            try:
                secret_store.remove(ref)
            except secret_store.SecretError:
                warning = "连接已移除，但系统凭据库未能清理旧密钥，请在系统钥匙串中检查 DataZone 项目"
        return {"ok": True, "warning": warning}

    @app.post("/api/spaces/{space_id}/model-profiles/import-legacy")
    def import_legacy(space_id: int, u=Depends(current), s: Session = Depends(db)):
        manage(s, u, space_id)
        if not os.getenv("LLM_API_KEY"):
            raise HTTPException(404, "未发现旧版环境配置")
        c = Connection(
            name="导入的模型连接",
            provider="custom",
            base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
            model=os.getenv("LLM_MODEL", "gpt-4.1-mini"),
        )
        return save(
            space_id,
            Draft(config=c, api_key=SecretStr(os.environ["LLM_API_KEY"])),
            u,
            s,
        )


def available_choices(s, u, space_id):
    from backend.permissions import member

    admin = member(s, u, space_id).role in ("admin", "owner")
    active = active_connection(s, space_id)
    profiles = (
        list(s.scalars(select(ModelProfile).where(ModelProfile.space_id == space_id)))
        if admin
        else ([active] if active else [])
    )
    return {
        "can_manage": admin,
        "active_id": active.id if active else None,
        "needs_refresh": [p.id for p in profiles if p.models is None or not p.models],
        "choices": [
            {"profile_id": p.id, "name": p.config["name"], "model": model}
            for p in profiles
            for model in dict.fromkeys([p.config["model"], *(p.models or [])])
        ],
    }


def resolve_question_model(s, u, space_id, profile_id=None, model=None):
    from backend.permissions import member

    active = active_connection(s, space_id)
    p = profile_in_space(s, space_id, profile_id) if profile_id else active
    if not p:
        raise HTTPException(409, "尚未配置问答模型，请先配置并启用模型")
    if member(s, u, space_id).role not in ("admin", "owner") and (not active or p.id != active.id):
        raise HTTPException(403, "只能使用管理员启用的模型连接")
    selected = model or p.config["model"]
    if selected not in [p.config["model"], *(p.models or [])]:
        raise HTTPException(422, "模型不在此连接的可用列表中，请刷新模型列表")
    return p, Connection(**{**p.config, "model": selected})
