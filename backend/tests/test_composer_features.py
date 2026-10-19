"""Model overrides + explicit search use the actual HTTP app and local fake providers."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import httpx
import pytest
from sqlalchemy import delete
from backend.app import DB, Chat, Message
from backend.search import SearchProfile
from backend.tests.conftest import make_test_chat


@pytest.fixture
def search_server():
    queries = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            queries.append(self.path)
            data = json.dumps(
                {
                    "results": [
                        {
                            "title": "公开搜索结果",
                            "url": "https://example.org/verified",
                            "content": "公开的网页说明，作为联网补充。",
                        }
                    ]
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = Thread(target=server.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{server.server_port}", queries
    server.shutdown()
    server.server_close()
    t.join(3)


def test_model_catalog_override_search_and_permissions(fake_model, search_server):
    url, calls = fake_model
    search_url, queries = search_server
    admin = httpx.Client(base_url="http://127.0.0.1:18765/api", timeout=30)
    reader = httpx.Client(base_url="http://127.0.0.1:18765/api", timeout=30)
    for c, id in [(admin, 1), (reader, 2)]:
        c.headers["Authorization"] = (
            "Bearer " + c.post("/auth/demo", json={"user_id": id}).json()["token"]
        )
    original = admin.get("/spaces/2/model-settings").json()["active"]["id"]
    profile = None
    chat = None
    with DB() as s:
        old = s.get(SearchProfile, 2)
        old_search = (dict(old.config), old.secret_ref) if old else None
    try:
        config = {
            "name": "模型切换验收",
            "base_url": url,
            "model": "local-contract-model",
            "auth": "none",
            "allow_private": True,
        }
        r = admin.post("/spaces/2/model-profiles", json={"config": config})
        r.raise_for_status()
        profile = r.json()["id"]
        admin.post(
            "/spaces/2/model-selection", json={"profile_id": profile}
        ).raise_for_status()
        r = admin.post(f"/spaces/2/model-profiles/{profile}/models", json={})
        r.raise_for_status()
        assert {
            c["model"] for c in r.json()["choices"] if c["profile_id"] == profile
        } == {"local-contract-model", "local-contract-pro"}
        r = reader.get("/spaces/2/model-choices")
        assert "base_url" not in r.text and "secret_ref" not in r.text
        assert (
            reader.post(
                f"/spaces/2/model-profiles/{profile}/models", json={}
            ).status_code
            == 403
        )
        assert (
            admin.post(
                f"/spaces/1/model-profiles/{profile}/models", json={}
            ).status_code
            == 404
        )
        chat = make_test_chat(reader, 2, 2)
        r = reader.post(
            f"/chats/{chat}/messages",
            json={
                "question": "产品上线前准备什么？",
                "profile_id": profile,
                "model": "local-contract-pro",
            },
        )
        r.raise_for_status()
        assert calls[-1]["model"] == "local-contract-pro"
        assert r.json()["messages"][-1]["model_label"] == "local-contract-pro"
        assert (
            admin.get("/spaces/2/model-settings").json()["active"]["model"]
            == "local-contract-model"
        )
        assert (
            reader.post(
                f"/chats/{chat}/messages",
                json={"question": "test", "profile_id": profile, "model": "not-listed"},
            ).status_code
            == 422
        )
        search_config = {
            "provider": "searxng",
            "base_url": search_url,
            "enabled": True,
            "allow_private": True,
            "allow_readers": False,
        }
        r = admin.put("/spaces/2/search-settings", json={"config": search_config})
        r.raise_for_status()
        assert (
            reader.put(
                "/spaces/2/search-settings", json={"config": search_config}
            ).status_code
            == 403
        )
        assert reader.get("/spaces/2/search-settings").json()["config"] is None
        n = len(calls)
        assert (
            reader.post(
                f"/chats/{chat}/messages",
                json={"question": "产品上线前准备什么？", "web_search": True},
            ).status_code
            == 403
        )
        assert len(queries) == 0 and len(calls) == n
        search_config["allow_readers"] = True
        admin.put(
            "/spaces/2/search-settings", json={"config": search_config}
        ).raise_for_status()
        r = reader.post(
            f"/chats/{chat}/messages",
            json={
                "question": "产品上线前准备什么？",
                "web_search": True,
                "model": "local-contract-pro",
            },
        )
        r.raise_for_status()
        answer = r.json()["messages"][-1]
        assert (
            any(c.get("kind") == "web" for c in answer["citations"])
            and not answer["restricted"]
        )
        assert len(queries) == 1 and "evidence" not in queries[0]
        payload = json.loads(calls[-1]["messages"][-1]["content"])
        assert any(
            e.get("kind") == "web" and e["url"] == "https://example.org/verified"
            for e in payload["evidence"]
        )
        assert any(e.get("kind") == "knowledge_base" for e in payload["evidence"])
        assert not reader.get(f"/chats/{chat}").json()["messages"][-1]["restricted"]
        reader.post(
            f"/chats/{chat}/messages", json={"question": "产品上线前准备什么？"}
        ).raise_for_status()
        assert len(queries) == 1  # Search is opt-in for each request.
        search_config["enabled"] = False
        admin.put(
            "/spaces/2/search-settings", json={"config": search_config}
        ).raise_for_status()
        assert (
            reader.post(
                f"/chats/{chat}/messages", json={"question": "问题", "web_search": True}
            ).status_code
            == 409
        )
    finally:
        admin.post("/spaces/2/model-selection", json={"profile_id": original})
        if profile:
            admin.delete(f"/spaces/2/model-profiles/{profile}")
        with DB.begin() as s:
            if chat:
                s.execute(delete(Message).where(Message.chat_id == chat))
                s.execute(delete(Chat).where(Chat.id == chat))
            p = s.get(SearchProfile, 2)
            if old_search:
                p.config, p.secret_ref = old_search
            elif p:
                s.delete(p)
        admin.close()
        reader.close()


def test_search_credentials_redacted_and_not_reused_across_providers():
    from backend.app import Space, Member
    from backend import secret_store
    from sqlalchemy import select

    client = httpx.Client(base_url="http://127.0.0.1:18765/api", timeout=30)
    client.headers["Authorization"] = (
        "Bearer " + client.post("/auth/demo", json={"user_id": 1}).json()["token"]
    )
    with DB.begin() as s:
        space = Space(name="独立搜索凭据验收", kind="enterprise")
        s.add(space)
        s.flush()
        id = space.id
        s.add(Member(space_id=id, user_id=1, role="admin"))
    ref = ""
    try:
        config = {"provider": "tavily", "enabled": True}
        r = client.put(
            f"/spaces/{id}/search-settings",
            json={"config": config, "api_key": "not-a-real-search-key-test"},
        )
        r.raise_for_status()
        assert "not-a-real-search-key-test" not in r.text
        assert (
            "not-a-real-search-key-test"
            not in client.get(f"/spaces/{id}/search-settings").text
        )
        with DB() as s:
            ref = s.get(SearchProfile, id).secret_ref
        assert ref and secret_store.get(ref) == "not-a-real-search-key-test"
        r = client.put(
            f"/spaces/{id}/search-settings",
            json={"config": {"provider": "brave", "enabled": True}},
        )
        assert r.status_code == 422
        assert (
            client.get(f"/spaces/{id}/search-settings").json()["provider"] == "tavily"
        )
    finally:
        with DB.begin() as s:
            s.execute(delete(SearchProfile).where(SearchProfile.space_id == id))
            s.execute(delete(Member).where(Member.space_id == id))
            s.execute(delete(Space).where(Space.id == id))
        if ref:
            secret_store.remove(ref)
        client.close()
