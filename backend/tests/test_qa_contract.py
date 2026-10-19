"""LLM-only answering and independent persisted application preferences."""

import json
import uuid
import httpx
import pytest
from sqlalchemy import delete
from backend.app import DB, Chat, Message, Library


@pytest.fixture
def admin():
    with httpx.Client(base_url="http://127.0.0.1:18765/api", timeout=30) as c:
        c.headers["Authorization"] = (
            "Bearer " + c.post("/auth/demo", json={"user_id": 1}).json()["token"]
        )
        yield c


def test_llm_required_failure_atomic_and_empty_evidence(admin, fake_model):
    url, calls = fake_model
    original = admin.get("/spaces/1/model-settings").json()["active"]["id"]
    chat = profile = lib = None
    config = {
        "name": "问答边界验收",
        "base_url": url,
        "model": "failure-model",
        "auth": "none",
        "allow_private": True,
    }
    try:
        lib = admin.post(
            "/spaces/1/libraries", json={"name": "无资料验收-" + uuid.uuid4().hex[:8]}
        ).json()["id"]
        chat = admin.post("/spaces/1/chats", json={"library_id": lib}).json()["id"]
        admin.post(
            "/spaces/1/model-selection", json={"profile_id": None}
        ).raise_for_status()
        n = len(calls)
        result = admin.post(
            f"/chats/{chat}/messages", json={"question": "有什么依据？"}
        )
        assert result.status_code == 409 and "模型" in result.json()["detail"]
        assert len(calls) == n
        assert admin.get(f"/chats/{chat}").json()["messages"] == []
        result = admin.post("/spaces/1/model-profiles", json={"config": config})
        result.raise_for_status()
        profile = result.json()["id"]
        admin.post(
            "/spaces/1/model-selection", json={"profile_id": profile}
        ).raise_for_status()
        result = admin.post(
            f"/chats/{chat}/messages", json={"question": "有什么依据？"}
        )
        assert result.status_code == 502 and "未生成回答" in result.json()["detail"]
        assert admin.get(f"/chats/{chat}").json()["messages"] == []
        assert admin.get(f"/chats/{chat}").json()["title"] == "新会话"
        # Empty retrieval still invokes the selected model with an explicit grounding instruction.
        config["model"] = "local-contract-model"
        admin.post(
            "/spaces/1/model-profiles", json={"id": profile, "config": config}
        ).raise_for_status()
        result = admin.post(
            f"/chats/{chat}/messages", json={"question": "有什么依据？"}
        )
        result.raise_for_status()
        context = json.loads(calls[-1]["messages"][-1]["content"])
        assert context["evidence"] == [] and context["relations"] == []
        assert "不使用模型常识补全" in calls[-1]["messages"][0]["content"]
        answer = result.json()["messages"][-1]
        assert answer["mode"] == "model" and answer["citations"] == []
        assert len(result.json()["messages"]) == 2
        # Deleting the active connection suspends QA rather than changing its mode.
        admin.delete(f"/spaces/1/model-profiles/{profile}").raise_for_status()
        profile = None
        n = len(calls)
        result = admin.post(f"/chats/{chat}/messages", json={"question": "再问一次"})
        assert result.status_code == 409 and len(calls) == n
        assert len(admin.get(f"/chats/{chat}").json()["messages"]) == 2
    finally:
        admin.post("/spaces/1/model-selection", json={"profile_id": original})
        if profile:
            admin.delete(f"/spaces/1/model-profiles/{profile}")
        with DB.begin() as s:
            if chat:
                s.execute(delete(Message).where(Message.chat_id == chat))
                s.execute(delete(Chat).where(Chat.id == chat))
            if lib:
                s.execute(delete(Library).where(Library.id == lib))


def test_settings_partial_updates_are_independent_and_validated(admin):
    from backend.app import User

    before = admin.get("/bootstrap").json()["user"]
    try:
        preferences = {
            "send_shortcut": "mod_enter",
            "default_scope": "global",
            "restore_session": False,
        }
        admin.patch("/settings", json=preferences).raise_for_status()
        user = admin.get("/bootstrap").json()["user"]
        assert user["name"] == before["name"]
        assert all(user["settings"][k] == v for k, v in preferences.items())
        admin.patch("/settings", json={"name": "设置验收"}).raise_for_status()
        user = admin.get("/bootstrap").json()["user"]
        assert user["name"] == "设置验收"
        assert all(user["settings"][k] == v for k, v in preferences.items())
        admin.patch("/settings", json={"theme": "light"}).raise_for_status()
        assert (
            admin.get("/bootstrap").json()["user"]["settings"]["send_shortcut"]
            == "mod_enter"
        )
        for payload in [
            {"send_shortcut": "invalid"},
            {"default_scope": "invalid"},
            {"name": "   "},
        ]:
            assert admin.patch("/settings", json=payload).status_code == 422
    finally:
        with DB.begin() as s:
            user = s.get(User, before["id"])
            user.name = before["name"]
            user.settings = before["settings"]
