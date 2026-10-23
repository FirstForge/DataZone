"""Real MySQL account contracts; only run against scripts/test_backend.py databases."""

import subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from urllib.parse import urlsplit, parse_qs
import httpx
import pytest
from sqlalchemy import delete
from backend.config import settings
from backend.db import DB
from backend.models import Token
from backend.auth_models import LoginAttempt, OneTimeToken
from backend.security import digest

BASE = "http://127.0.0.1:18766/api"
PASSWORD = "correct-test-password-2026"


def client():
    return httpx.Client(
        base_url=BASE, headers={"Origin": settings.public_url}, timeout=30
    )


def token(link):
    return parse_qs(urlsplit(link["url"]).fragment)[
        "invite" if "#invite=" in link["url"] else "reset"
    ][0]


@pytest.fixture(scope="module", autouse=True)
def account_server():
    assert "accounts_test" in settings.database_url, "Never run against a user database"
    log = open(settings.data_dir / "api-test.log", "w")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.app:app",
            "--host",
            "127.0.0.1",
            "--port",
            "18766",
            "--no-access-log",
        ],
        stdout=log,
        stderr=log,
    )
    try:
        for _ in range(60):
            if proc.poll() is not None:
                raise RuntimeError("API stopped; inspect api-test.log")
            try:
                if httpx.get(BASE + "/auth/status").status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.3)
        with client() as c:
            state = c.get("/auth/status").json()
            assert not state["initialized"] and not state["legacy"]
            p = dict(
                username="owner",
                password=PASSWORD,
                name="Owner",
                team_name="Initial team",
                setup_key=(settings.data_dir / "setup-key").read_text().strip(),
            )
            assert (
                c.post("/auth/setup", json={**p, "setup_key": "bad-key"}).status_code
                == 403
            )
            with ThreadPoolExecutor(2) as pool:
                results = list(
                    pool.map(
                        lambda _: httpx.post(
                            BASE + "/auth/setup",
                            json=p,
                            headers={"Origin": settings.public_url},
                            timeout=30,
                        ),
                        range(2),
                    )
                )
            assert sorted(r.status_code for r in results) == [200, 409]
        yield
    finally:
        proc.terminate()
        proc.wait(15)
        log.close()


@pytest.fixture(autouse=True)
def clear_throttles(account_server):
    with DB.begin() as s:
        s.execute(delete(LoginAttempt))


@pytest.fixture
def admin():
    with client() as c:
        r = c.post("/auth/login", json={"username": "owner", "password": PASSWORD})
        assert r.status_code == 200, r.text
        yield c


def team(c, name):
    r = c.post("/spaces", json={"name": name})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def invite(c, space, role="reader"):
    r = c.post(f"/spaces/{space}/invitations", json={"role": role})
    assert r.status_code == 200, r.text
    return r.json()


def join(c, link, name):
    r = c.post(
        "/auth/invitations/accept",
        json={
            "token": token(link),
            "username": name,
            "password": PASSWORD,
            "name": name,
        },
    )
    assert r.status_code == 200, r.text
    return r.json()


def test_login_cookie_csrf_logout_and_expiry(admin):
    assert admin.get("/auth/me").json()["instance_admin"]
    assert admin.post("/auth/demo", json={"user_id": 1}).status_code == 404
    with client() as c:
        assert (
            c.post(
                "/auth/login", json={"username": "owner", "password": "wrong"}
            ).status_code
            == 401
        )
        result = c.post("/auth/login", json={"username": "owner", "password": PASSWORD})
        assert "httponly" in result.headers["set-cookie"].lower()
        assert "token" not in result.json()
        assert (
            c.post(
                "/spaces",
                json={"name": "CSRF"},
                headers={"Origin": "https://evil.invalid"},
            ).status_code
            == 403
        )
        assert (
            c.post("/spaces", json={"name": "CSRF"}, headers={"Origin": ""}).status_code
            == 403
        )
        raw = c.cookies.get("datazone_session")
        with DB.begin() as s:
            s.get(Token, digest(raw)).expires = datetime.utcnow() - timedelta(seconds=1)
        assert c.get("/auth/me").status_code == 401
        c.post("/auth/login", json={"username": "owner", "password": PASSWORD})
        assert c.post("/auth/logout", json={}).status_code == 200
        assert c.get("/auth/me").status_code == 401


def test_login_limit():
    with client() as c:
        codes = [
            c.post(
                "/auth/login", json={"username": "missing", "password": "wrong"}
            ).status_code
            for _ in range(11)
        ]
        assert codes[:10] == [401] * 10 and codes[-1] == 429


def test_invitation_replay_revoke_expiry_existing_account_and_isolation(admin):
    a = team(admin, "A")
    b = team(admin, "B")
    link = invite(admin, a)
    with client() as reader:
        u = join(reader, link, "reader-one")
        assert not u["instance_admin"]
        assert reader.get(f"/spaces/{b}/overview").status_code == 403
        assert reader.get("/admin/accounts").status_code == 403
        assert reader.post(f"/spaces/{a}/invitations", json={}).status_code == 403
        assert (
            reader.post(
                f"/spaces/{a}/model-profiles",
                json={
                    "config": {
                        "name": "forbidden",
                        "base_url": "https://example.com",
                        "model": "m",
                        "auth": "none",
                    }
                },
            ).status_code
            == 403
        )
        replay = reader.post(
            "/auth/invitations/accept",
            json={"token": token(link), "username": "reader-one", "password": PASSWORD},
        )
        assert replay.status_code == 410
        other = invite(admin, b)
        assert (
            reader.post(
                "/auth/invitations/accept",
                json={
                    "token": token(other),
                    "username": "reader-one",
                    "password": "wrong",
                },
            ).status_code
            == 401
        )
        join(reader, other, "reader-one")
        assert reader.get(f"/spaces/{b}/overview").status_code == 200
    expired = invite(admin, a)
    with DB.begin() as s:
        s.get(OneTimeToken, expired["id"]).expires = datetime.utcnow() - timedelta(
            seconds=1
        )
    revoked = invite(admin, a)
    assert admin.delete(f"/spaces/{a}/invitations/{revoked['id']}").status_code == 200
    with client() as c:
        for item in (expired, revoked):
            assert (
                c.post(
                    "/auth/invitations/accept",
                    json={
                        "token": token(item),
                        "username": "unused",
                        "password": PASSWORD,
                    },
                ).status_code
                == 410
            )
    # Duplicate acceptance across two requests must consume the link only once.
    shared = invite(admin, a)
    payload = {
        "token": token(shared),
        "username": "parallel-user",
        "password": PASSWORD,
    }
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(
                lambda _: httpx.post(
                    BASE + "/auth/invitations/accept",
                    json=payload,
                    headers={"Origin": settings.public_url},
                    timeout=30,
                ),
                range(2),
            )
        )
    assert sorted(r.status_code for r in results) == [200, 410]


def test_roles_transfer_removal_and_private_chats(admin):
    space = team(admin, "Ownership")
    with client() as reader:
        u = join(reader, invite(admin, space), "ownership-reader")
        private = reader.post(f"/spaces/{space}/chats", json={}).json()["id"]
        assert admin.get("/chats/" + private).status_code in (403, 404)
        assert admin.delete(f"/spaces/{space}/members/1").status_code == 409
        assert (
            admin.patch(
                f"/spaces/{space}/members/1/role", json={"role": "reader"}
            ).status_code
            == 409
        )
        assert (
            admin.patch(
                f"/spaces/{space}/members/{u['id']}/role", json={"role": "admin"}
            ).status_code
            == 200
        )
        assert (
            admin.post(f"/spaces/{space}/owner/{u['id']}", json={}).status_code == 200
        )
        assert admin.post(f"/spaces/{space}/invitations", json={}).status_code == 403
        assert reader.delete(f"/spaces/{space}/members/{u['id']}").status_code == 409
        assert reader.delete(f"/spaces/{space}/members/1").status_code == 200
        assert admin.get(f"/spaces/{space}/overview").status_code == 403
        assert admin.get("/admin/accounts").status_code == 200


def test_reset_change_disable_and_session_revocation(admin):
    space = team(admin, "Recovery")
    with client() as reader, client() as second:
        u = join(reader, invite(admin, space), "reset-reader")
        second.post(
            "/auth/login", json={"username": "reset-reader", "password": PASSWORD}
        ).raise_for_status()
        link = admin.post(f"/admin/accounts/{u['id']}/reset-link", json={}).json()
        new = "changed-password-2026"
        assert (
            reader.post(
                "/auth/password/reset", json={"token": token(link), "password": new}
            ).status_code
            == 200
        )
        assert second.get("/auth/me").status_code == 401
        assert (
            reader.post(
                "/auth/password/reset", json={"token": token(link), "password": new}
            ).status_code
            == 410
        )
        assert (
            reader.post(
                "/auth/login", json={"username": "reset-reader", "password": PASSWORD}
            ).status_code
            == 401
        )
        reader.post(
            "/auth/login", json={"username": "reset-reader", "password": new}
        ).raise_for_status()
        assert (
            reader.post(
                "/auth/password", json={"old_password": new, "new_password": PASSWORD}
            ).status_code
            == 200
        )
        assert reader.get("/auth/me").status_code == 401
        reader.post(
            "/auth/login", json={"username": "reset-reader", "password": PASSWORD}
        ).raise_for_status()
        assert (
            admin.patch(
                f"/admin/accounts/{u['id']}", json={"active": False}
            ).status_code
            == 200
        )
        assert reader.get("/auth/me").status_code == 401
        assert (
            reader.post(
                "/auth/login", json={"username": "reset-reader", "password": PASSWORD}
            ).status_code
            == 401
        )
        assert (
            admin.patch("/admin/accounts/1", json={"active": False}).status_code == 409
        )


def test_reset_expiry_and_personal_space(admin):
    space = team(admin, "Expiry")
    with client() as c:
        user = join(c, invite(admin, space), "expiry-reader")
        own = c.get("/bootstrap").json()["spaces"]
        assert sum(x["kind"] == "personal" for x in own) == 1
        link = admin.post(f"/admin/accounts/{user['id']}/reset-link", json={}).json()
        with DB.begin() as s:
            s.get(OneTimeToken, link["id"]).expires = datetime.utcnow() - timedelta(
                seconds=1
            )
        assert (
            c.post(
                "/auth/password/reset",
                json={"token": token(link), "password": PASSWORD},
            ).status_code
            == 410
        )
