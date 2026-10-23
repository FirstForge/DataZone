"""Real account lifecycle and server-side browser sessions."""

from datetime import datetime, timedelta
import secrets
from fastapi import APIRouter, Depends, HTTPException, Request as HTTPRequest, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, delete, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from backend.config import settings
from backend.models import User, Token, Space, Member
from backend.auth_models import Instance, OneTimeToken, LoginAttempt
from backend.permissions import db
from backend.security import COOKIE, SESSION_SECONDS, digest, username, password, verify

router = APIRouter()


def current(request: HTTPRequest, s: Session = Depends(db)):
    state = s.get(Instance, 1)
    if not state or not state.initialized:
        raise HTTPException(401, "实例尚未初始化或旧账号尚未转换")
    raw = request.cookies.get(COOKIE, "")
    if settings.demo and request.headers.get("authorization", "").startswith("Bearer "):
        raw = request.headers["authorization"][7:]
    t = s.get(Token, digest(raw)) if raw else None
    u = s.get(User, t.user_id) if t else None
    if not t or t.expires <= datetime.utcnow() or not u or not u.active:
        raise HTTPException(401, "登录已失效，请重新登录")
    return u


def session(s, u, response):
    raw = secrets.token_urlsafe(40)
    s.add(
        Token(
            id=digest(raw),
            user_id=u.id,
            expires=datetime.utcnow() + timedelta(seconds=SESSION_SECONDS),
        )
    )
    response.set_cookie(
        COOKIE,
        raw,
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=settings.secure_cookie,
        samesite="lax",
        path="/api",
    )
    response.headers["Cache-Control"] = "no-store"
    return raw


def revoke_sessions(s, user_id):
    s.execute(delete(Token).where(Token.user_id == user_id))


def safe_user(u):
    return dict(
        id=u.id, username=u.username, name=u.name, instance_admin=u.instance_admin
    )


def require_instance_admin(u):
    if not u.instance_admin:
        raise HTTPException(403, "仅实例管理员可以维护账号")


def add_personal(s, u):
    space = Space(name=u.name + "的个人空间", kind="personal")
    s.add(space)
    s.flush()
    s.add(Member(space_id=space.id, user_id=u.id, role="owner"))


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class Setup(Credentials):
    setup_key: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=60)
    team_name: str = Field(default="", max_length=100)


@router.get("/api/auth/status")
def status(s: Session = Depends(db)):
    state = s.get(Instance, 1)
    legacy = bool(s.scalar(select(func.count()).select_from(User))) and not (
        state and state.initialized
    )
    return dict(
        initialized=bool(state and state.initialized), legacy=legacy, demo=settings.demo
    )


@router.post("/api/auth/setup")
def setup(p: Setup, response: Response, s: Session = Depends(db)):
    state = s.scalar(select(Instance).where(Instance.id == 1).with_for_update())
    if not state or state.initialized:
        raise HTTPException(409, "实例已初始化或尚未运行初始化命令")
    if s.scalar(select(func.count()).select_from(User)):
        raise HTTPException(409, "检测到旧资料，请先备份并使用维护命令转换账号")
    if not state.setup_hash or not secrets.compare_digest(
        state.setup_hash, digest(p.setup_key)
    ):
        raise HTTPException(403, "初始化密钥无效")
    u = User(
        username=username(p.username),
        password_hash=password(p.password),
        name=p.name.strip() or p.username,
        instance_admin=True,
        active=True,
        plan="Self-hosted",
        settings={},
    )
    s.add(u)
    s.flush()
    add_personal(s, u)
    if p.team_name.strip():
        team = Space(name=p.team_name.strip(), kind="enterprise")
        s.add(team)
        s.flush()
        s.add(Member(space_id=team.id, user_id=u.id, role="owner"))
    state.initialized = True
    state.setup_hash = ""
    session(s, u, response)
    s.commit()
    return safe_user(u)


def throttle(s, request, name):
    # Shared records and locks work across API workers. Untrusted forwarded headers are ignored.
    now = datetime.utcnow()
    for key, maximum in [
        ("ip:" + request.client.host, 300),
        ("account:" + name.lower(), 10),
    ]:
        key = digest(key)
        row = s.scalar(
            select(LoginAttempt).where(LoginAttempt.id == key).with_for_update()
        )
        if not row:
            try:
                with s.begin_nested():
                    s.add(LoginAttempt(id=key, count=0, window=now))
                    s.flush()
            except IntegrityError:
                pass
            row = s.scalar(
                select(LoginAttempt).where(LoginAttempt.id == key).with_for_update()
            )
        if now - row.window >= timedelta(minutes=15):
            row.window = now
            row.count = 0
        row.count += 1
        if row.count > maximum:
            s.commit()
            raise HTTPException(
                429, "尝试次数过多，请十五分钟后再试", headers={"Retry-After": "900"}
            )
    s.commit()


@router.post("/api/auth/login")
def login(
    p: Credentials, request: HTTPRequest, response: Response, s: Session = Depends(db)
):
    throttle(s, request, p.username)
    u = s.scalar(
        select(User)
        .where(User.username == p.username.strip().lower())
        .with_for_update()
    )
    valid = verify(u.password_hash if u else "", p.password)
    if not u or not valid or not u.active:
        raise HTTPException(401, "用户名或密码错误，或账号已停用")
    session(s, u, response)
    s.commit()
    return safe_user(u)


@router.post("/api/auth/logout")
def logout(
    request: HTTPRequest,
    response: Response,
    u=Depends(current),
    s: Session = Depends(db),
):
    raw = request.cookies.get(COOKIE, "") or (
        request.headers.get("authorization", "")[7:] if settings.demo else ""
    )
    s.execute(delete(Token).where(Token.id == digest(raw)))
    s.commit()
    response.delete_cookie(COOKIE, path="/api")
    return {"ok": True}


@router.get("/api/auth/me")
def me(u=Depends(current)):
    return safe_user(u)


class PasswordChange(BaseModel):
    old_password: str = Field(max_length=128)
    new_password: str = Field(max_length=128)


@router.post("/api/auth/password")
def change_password(
    p: PasswordChange, response: Response, u=Depends(current), s: Session = Depends(db)
):
    locked = s.scalar(select(User).where(User.id == u.id).with_for_update())
    if not verify(locked.password_hash, p.old_password):
        raise HTTPException(400, "当前密码错误")
    locked.password_hash = password(p.new_password)
    revoke_sessions(s, u.id)
    s.commit()
    response.delete_cookie(COOKIE, path="/api")
    return {"ok": True}


class AcceptLink(Credentials):
    token: str = Field(min_length=20, max_length=128)
    name: str = Field(default="", max_length=60)


def account_link(s, raw, kind):
    item = s.scalar(
        select(OneTimeToken)
        .where(OneTimeToken.id == digest(raw))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if (
        not item
        or item.kind != kind
        or item.consumed
        or item.revoked
        or item.expires <= datetime.utcnow()
    ):
        raise HTTPException(410, "链接已失效、已撤销或已使用，请联系管理员")
    return item


def new_link(s, kind, user_id=None, space_id=None, role="reader"):
    raw = secrets.token_urlsafe(40)
    link = OneTimeToken(
        id=digest(raw),
        kind=kind,
        user_id=user_id,
        space_id=space_id,
        role=role,
        expires=datetime.utcnow() + timedelta(hours=24)
        if kind == "invite"
        else datetime.utcnow() + timedelta(minutes=30),
        consumed=False,
        revoked=False,
    )
    s.add(link)
    return {
        "id": link.id,
        "url": settings.public_url + "/#" + kind + "=" + raw,
        "expires": link.expires.isoformat() + "Z",
    }


@router.post("/api/auth/invitations/accept")
def accept_invitation(
    p: AcceptLink, request: HTTPRequest, response: Response, s: Session = Depends(db)
):
    throttle(s, request, p.username)
    preview = s.get(OneTimeToken, digest(p.token))
    if not preview or preview.kind != "invite":
        raise HTTPException(410, "邀请链接无效")
    space = s.scalar(
        select(Space).where(Space.id == preview.space_id).with_for_update()
    )
    link = account_link(s, p.token, "invite")
    if not space or space.kind != "enterprise":
        raise HTTPException(410, "团队已不存在")
    name = username(p.username)
    u = s.scalar(select(User).where(User.username == name).with_for_update())
    if link.user_id:
        target = s.scalar(select(User).where(User.id == link.user_id).with_for_update())
        if not target or target.username or (u and u.id != target.id):
            raise HTTPException(409, "原账号已认领或用户名已占用")
        target.username = name
        target.password_hash = password(p.password)
        target.active = True
        u = target
        personal = s.scalar(
            select(Member.id)
            .join(Space, Member.space_id == Space.id)
            .where(Member.user_id == u.id, Space.kind == "personal")
        )
        if not personal:
            add_personal(s, u)
    elif u:
        if not verify(u.password_hash, p.password) or not u.active:
            raise HTTPException(401, "已有账号请使用当前密码接受邀请")
    else:
        u = User(
            username=name,
            password_hash=password(p.password),
            name=p.name.strip() or name,
            active=True,
            instance_admin=False,
            plan="Self-hosted",
            settings={},
        )
        s.add(u)
        try:
            s.flush()
        except IntegrityError:
            s.rollback()
            raise HTTPException(
                409, "用户名已被使用，请登录已有账号后接受邀请"
            ) from None
        add_personal(s, u)
    existing = s.scalar(
        select(Member).where(Member.user_id == u.id, Member.space_id == link.space_id)
    )
    if not existing:
        s.add(Member(user_id=u.id, space_id=link.space_id, role=link.role))
    link.consumed = True
    session(s, u, response)
    try:
        s.commit()
    except IntegrityError:
        s.rollback()
        raise HTTPException(409, "账号或成员信息刚刚发生变化，请重试") from None
    return safe_user(u)


class ResetPassword(BaseModel):
    token: str = Field(min_length=20, max_length=128)
    password: str = Field(max_length=128)


@router.post("/api/auth/password/reset")
def reset_password(p: ResetPassword, response: Response, s: Session = Depends(db)):
    link = account_link(s, p.token, "reset")
    u = s.scalar(select(User).where(User.id == link.user_id).with_for_update())
    if not u or not u.active:
        raise HTTPException(410, "账号不可用，请联系管理员")
    u.password_hash = password(p.password)
    link.consumed = True
    revoke_sessions(s, u.id)
    # Invalidate other reset links too.
    for item in s.scalars(
        select(OneTimeToken).where(
            OneTimeToken.user_id == u.id, OneTimeToken.kind == "reset"
        )
    ):
        item.revoked = True
    s.commit()
    response.delete_cookie(COOKIE, path="/api")
    return {"ok": True}


class AccountUpdate(BaseModel):
    active: bool


@router.get("/api/admin/accounts")
def accounts(u=Depends(current), s: Session = Depends(db)):
    require_instance_admin(u)
    return [
        {**safe_user(x), "active": x.active}
        for x in s.scalars(select(User).order_by(User.id))
    ]


@router.patch("/api/admin/accounts/{user_id}")
def update_account(
    user_id: int, p: AccountUpdate, u=Depends(current), s: Session = Depends(db)
):
    require_instance_admin(u)
    target = s.scalar(select(User).where(User.id == user_id).with_for_update())
    if not target:
        raise HTTPException(404, "账号不存在")
    if target.instance_admin and not p.active:
        raise HTTPException(409, "实例管理员不能在这里停用")
    if not p.active:
        ownerships = s.scalars(
            select(Member)
            .join(Space, Member.space_id == Space.id)
            .where(
                Member.user_id == user_id,
                Member.role == "owner",
                Space.kind == "enterprise",
            )
        ).all()
        if ownerships:
            raise HTTPException(409, "该账号仍是团队所有者，请先转让团队所有权")
    target.active = p.active
    if not p.active:
        revoke_sessions(s, user_id)
        for item in s.scalars(
            select(OneTimeToken).where(OneTimeToken.user_id == user_id)
        ):
            item.revoked = True
    s.commit()
    return {"ok": True}


@router.post("/api/admin/accounts/{user_id}/reset-link")
def reset_link(user_id: int, u=Depends(current), s: Session = Depends(db)):
    require_instance_admin(u)
    target = s.get(User, user_id)
    if not target or not target.active or not target.username:
        raise HTTPException(404, "可用账号不存在")
    for item in s.scalars(
        select(OneTimeToken).where(
            OneTimeToken.user_id == user_id, OneTimeToken.kind == "reset"
        )
    ):
        item.revoked = True
    result = new_link(s, "reset", user_id=user_id)
    s.commit()
    return result


class DemoLogin(BaseModel):
    user_id: int = 1


@router.post("/api/auth/demo")
def demo_login(p: DemoLogin, response: Response, s: Session = Depends(db)):
    if not settings.demo:
        raise HTTPException(404, "接口不存在")
    u = s.get(User, p.user_id) if p.user_id in (1, 2) else None
    if not u:
        raise HTTPException(400, "无效演示账号")
    raw = session(s, u, response)
    s.commit()
    return {"token": raw}
