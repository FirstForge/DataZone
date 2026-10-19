"""Real database + a local fake model server, with no third-party keys or calls."""

import json
import pytest
import httpx
from backend.tests.conftest import make_test_chat
from backend.app import DB, Chat, Message
from backend.model_config import ModelProfile
from sqlalchemy import delete


@pytest.fixture(scope="module")
def clients():
    a = httpx.Client(base_url="http://127.0.0.1:18765/api", timeout=30)
    r = httpx.Client(base_url="http://127.0.0.1:18765/api", timeout=30)
    for client, user in [(a, 1), (r, 2)]:
        client.headers["Authorization"] = (
            "Bearer "
            + client.post("/auth/demo", json={"user_id": user}).json()["token"]
        )
    yield a, r
    a.close()
    r.close()


def test_permissions_selection_and_actual_qa(clients, fake_model):
    admin, reader = clients
    url, calls = fake_model
    original = admin.get("/spaces/2/model-settings").json()["active"]["id"]
    config = {
        "name": "隔离接口验收",
        "provider": "custom",
        "protocol": "openai_chat",
        "base_url": url,
        "model": "local-contract-model",
        "auth": "none",
        "allow_private": True,
    }
    payload = {"config": config}
    id = None
    chat = None
    try:
        assert reader.post("/spaces/2/model-profiles", json=payload).status_code == 403
        assert (
            reader.post("/spaces/2/model-profiles/test", json=payload).status_code
            == 403
        )
        assert reader.get("/spaces/1/model-settings").status_code == 403
        result = admin.post("/spaces/2/model-profiles/models", json=payload)
        assert result.status_code == 200, result.text
        assert result.json()["models"] == ["local-contract-model", "local-contract-pro"]
        result = admin.post("/spaces/2/model-profiles/test", json=payload)
        assert result.status_code == 200, result.text
        assert calls[-1]["messages"][-1]["content"] == "Reply with OK."
        assert "NASA" not in json.dumps(calls[-1])
        result = admin.post("/spaces/2/model-profiles", json=payload)
        assert result.status_code == 200, result.text
        id = result.json()["id"]
        assert admin.get("/spaces/2/model-settings").json()["active"]["id"] == original
        assert (
            admin.post("/spaces/1/model-selection", json={"profile_id": id}).status_code
            == 404
        )
        assert (
            reader.post(
                "/spaces/2/model-selection", json={"profile_id": id}
            ).status_code
            == 403
        )
        assert (
            admin.post("/spaces/2/model-selection", json={"profile_id": id}).status_code
            == 200
        )
        assert reader.get("/spaces/2/model-settings").json()["profiles"] == []
        assert (
            reader.get("/spaces/2/overview").json()["model"]["model"]
            == "local-contract-model"
        )
        chat = make_test_chat(reader, 2, 2)
        result = reader.post(
            "/chats/" + chat + "/messages",
            json={"question": "产品上线前需要准备什么？"},
        )
        assert result.status_code == 200, result.text
        answer = result.json()["messages"][-1]
        assert (
            answer["mode"] == "model"
            and answer["model_label"] == "local-contract-model"
            and answer["citations"]
        )
        assert "管理层预算" not in json.dumps(calls[-1], ensure_ascii=False)
        assert (
            admin.post(
                "/spaces/2/model-selection", json={"profile_id": None}
            ).status_code
            == 200
        )
        assert not reader.get("/spaces/2/overview").json()["model"]["configured"]
    finally:
        admin.post("/spaces/2/model-selection", json={"profile_id": original})
        if id:
            admin.delete("/spaces/2/model-profiles/" + id)
        if chat:
            with DB.begin() as s:
                s.execute(delete(Message).where(Message.chat_id == chat))
                s.execute(delete(Chat).where(Chat.id == chat))


def test_secret_never_reflected_and_old_endpoint_key_not_reused(clients):
    admin, reader = clients
    config = {
        "name": "临时密钥验收",
        "base_url": "https://api.example.com/v1",
        "model": "test",
        "auth": "bearer",
    }
    id = None
    try:
        result = admin.post(
            "/spaces/1/model-profiles",
            json={"config": config, "api_key": "not-a-real-api-key-dz-test"},
        )
        assert result.status_code == 200, result.text
        assert "not-a-real-api-key" not in result.text
        id = result.json()["id"]
        settings = admin.get("/spaces/1/model-settings")
        assert "not-a-real-api-key" not in settings.text
        with DB() as s:
            p = s.get(ModelProfile, id)
            assert p.secret_ref and "not-a-real-api-key" not in json.dumps(p.config)
        changed = {**config, "base_url": "https://different.example.com/v1"}
        result = admin.post(
            "/spaces/1/model-profiles/test", json={"id": id, "config": changed}
        )
        assert result.status_code == 422 and "重新输入" in result.json()["detail"]
        invalid = {**config, "base_url": "file:///private/secret"}
        result = admin.post(
            "/spaces/1/model-profiles",
            json={"config": invalid, "api_key": "not-a-real-api-key-dz-test"},
        )
        assert result.status_code == 422 and "not-a-real-api-key" not in result.text
    finally:
        if id:
            admin.delete("/spaces/1/model-profiles/" + id)
