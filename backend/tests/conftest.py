"""Local model HTTP server; never calls a paid provider."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import pytest
import httpx


@pytest.fixture(scope="module")
def fake_model():
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            body = json.dumps(
                {"data": [{"id": "local-contract-model"}, {"id": "local-contract-pro"}]}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            payload = json.loads(
                self.rfile.read(int(self.headers.get("Content-Length", "0")))
            )
            calls.append(payload)
            if payload.get("model") == "failure-model":
                self.send_response(500)
                self.end_headers()
                self.wfile.write(b'{"error":{"message":"local test failure"}}')
                return
            body = json.dumps(
                {
                    "model": payload.get("model", "local-contract-model"),
                    "choices": [
                        {"message": {"content": "模拟模型已根据本次证据回答 [1]"}}
                    ],
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}", calls
    server.shutdown()
    server.server_close()
    thread.join(3)


@pytest.fixture(scope="module")
def configured_models(fake_model):
    url, calls = fake_model
    with httpx.Client(base_url="http://127.0.0.1:18765/api", timeout=30) as admin:
        admin.headers["Authorization"] = (
            "Bearer " + admin.post("/auth/demo", json={"user_id": 1}).json()["token"]
        )
        profiles = []
        try:
            for space in [1, 2]:
                original = admin.get(f"/spaces/{space}/model-settings").json()[
                    "active"
                ]["id"]
                result = admin.post(
                    f"/spaces/{space}/model-profiles",
                    json={
                        "config": {
                            "name": "临时问答验收",
                            "base_url": url,
                            "model": "local-contract-model",
                            "auth": "none",
                            "allow_private": True,
                        }
                    },
                )
                result.raise_for_status()
                id = result.json()["id"]
                profiles.append((space, original, id))
                admin.post(
                    f"/spaces/{space}/model-selection", json={"profile_id": id}
                ).raise_for_status()
            yield calls
        finally:
            for space, original, id in profiles:
                admin.post(
                    f"/spaces/{space}/model-selection", json={"profile_id": original}
                ).raise_for_status()
                admin.delete(f"/spaces/{space}/model-profiles/{id}").raise_for_status()


def make_test_chat(client, space, library):
    """Independent lifecycle fixture, never reuse or alter a user's existing empty chat."""
    from backend.app import DB, Chat, uid

    user = client.get("/bootstrap").json()["user"]["id"]
    id = uid()
    with DB.begin() as s:
        s.add(
            Chat(
                id=id, user_id=user, space_id=space, library_id=library, title="新会话"
            )
        )
    return id


@pytest.fixture(scope="module", autouse=True)
def prevent_real_data_changes(request):
    """Refuse integration tests against normal user databases, even when called directly."""
    if request.module.__name__.split(".")[-1] in (
        "test_llm",
        "test_encrypted_store",
        "test_backup_validation",
    ):
        return
    from backend.config import settings

    assert settings.database_url and settings.database_url.split("?")[0].endswith(
        "_test"
    ), "请使用 scripts/test_backend.py；禁止对正常用户数据库运行集成测试"
