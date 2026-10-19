"""Real local MySQL + Neo4j integration tests; disposable test library only."""

import time
import uuid
import pytest
import httpx
from backend.tests.conftest import make_test_chat
from backend.app import (
    DB,
    Access,
    Library,
    Document,
    Job,
    Chat,
    Message,
    Request,
    graph,
    project,
)
from sqlalchemy import delete, select

BASE = "http://127.0.0.1:18765/api"


@pytest.fixture(scope="module")
def setup(configured_models):
    admin = httpx.Client(base_url=BASE, timeout=30)
    reader = httpx.Client(base_url=BASE, timeout=30)
    for c, id in [(admin, 1), (reader, 2)]:
        c.headers["Authorization"] = (
            "Bearer " + c.post("/auth/demo", json={"user_id": id}).json()["token"]
        )
    name = "集成验收-" + uuid.uuid4().hex[:8]
    lib = admin.post("/spaces/2/libraries", json={"name": name}).json()["id"]
    admin.patch(
        f"/libraries/{lib}/members/2", json={"read": True, "download": False}
    ).raise_for_status()
    yield admin, reader, lib
    # Remove only records created within this test's isolated library.
    with DB.begin() as s:
        ids = list(s.scalars(select(Document.id).where(Document.library_id == lib)))
        chats = list(s.scalars(select(Chat.id).where(Chat.library_id == lib)))
        with graph.session() as gs:
            gs.run(
                "MATCH (n:Entity {library_id:$lib}) DETACH DELETE n", lib=lib
            ).consume()
        s.execute(delete(Message).where(Message.chat_id.in_(chats)))
        s.execute(delete(Chat).where(Chat.id.in_(chats)))
        s.execute(delete(Request).where(Request.document_id.in_(ids)))
        s.execute(delete(Job).where(Job.document_id.in_(ids)))
        s.execute(delete(Document).where(Document.id.in_(ids)))
        s.execute(delete(Access).where(Access.library_id == lib))
        s.execute(delete(Library).where(Library.id == lib))
    admin.close()
    reader.close()


def wait_ready(client, id):
    for _ in range(60):
        d = client.get("/documents/" + id).json()
        if d.get("status") == "ready":
            return d
        assert d.get("status") != "failed", d
        time.sleep(0.3)
    raise AssertionError("processing timeout")


def test_auth_and_space_isolation(setup):
    admin, reader, lib = setup
    assert httpx.get(BASE + "/bootstrap").status_code == 401
    assert reader.get("/spaces/1/overview").status_code == 403
    assert reader.get("/spaces/1/graph").status_code == 403
    assert reader.get("/spaces/2/graph?library_id=4").status_code == 403
    assert reader.get("/spaces/2/members").status_code == 403
    assert 4 not in [
        l["id"] for l in reader.get("/spaces/2/overview").json()["libraries"]
    ]


def test_pending_approval_graph_and_download(setup):
    admin, reader, lib = setup
    p = reader.post(
        "/documents/text",
        json={
            "library_id": lib,
            "title": "审核流程测试",
            "content": "验收项目｜依赖｜独特验收节点\n独特验收节点的负责人是测试团队。",
        },
    )
    assert p.status_code == 200, p.text
    id = p.json()["id"]
    assert p.json()["status"] == "pending"
    assert (
        reader.post("/documents/" + id + "/review", json={"approve": True}).status_code
        == 403
    )
    assert not reader.get(f"/spaces/2/graph?library_id={lib}").json()["edges"]
    assert (
        admin.post("/documents/" + id + "/review", json={"approve": True}).status_code
        == 200
    )
    assert (
        admin.post("/documents/" + id + "/review", json={"approve": True}).status_code
        == 409
    )
    wait_ready(admin, id)
    g = reader.get(f"/spaces/2/graph?library_id={lib}").json()
    assert g["edges"][0]["data"]["evidence"] == "验收项目｜依赖｜独特验收节点"
    with DB() as s:
        project(s.get(Document, id))
    assert len(reader.get(f"/spaces/2/graph?library_id={lib}").json()["edges"]) == len(
        g["edges"]
    )
    assert reader.get("/documents/" + id + "/download").status_code == 403
    request = reader.post(
        "/documents/" + id + "/request", json={"reason": "测试下载授权"}
    ).json()["id"]
    assert (
        reader.post(
            "/requests/" + request + "/review", json={"approve": True}
        ).status_code
        == 403
    )
    assert (
        admin.post(
            "/requests/" + request + "/review", json={"approve": True}
        ).status_code
        == 200
    )
    assert reader.get("/documents/" + id + "/download").status_code == 200
    chat = make_test_chat(reader, 2, lib)
    assert admin.get("/chats/" + chat).status_code == 404
    answer = reader.post(
        "/chats/" + chat + "/messages", json={"question": "独特验收节点由谁负责？"}
    ).json()
    assert [m["role"] for m in answer["messages"]] == ["user", "assistant"]
    assert id in [c["id"] for c in answer["messages"][-1]["citations"]]
    # Revoke all read access; no document/graph/history may escape.
    assert (
        admin.patch(f"/libraries/{lib}/members/2", json={"read": False}).status_code
        == 200
    )
    assert reader.get("/documents/" + id).status_code == 403
    assert reader.get("/documents/" + id + "/download").status_code == 403
    assert reader.get("/chats/" + chat).status_code == 403
    assert reader.get(f"/spaces/2/graph?library_id={lib}").status_code == 403
    assert (
        admin.patch(
            f"/libraries/{lib}/members/2", json={"read": True, "download": False}
        ).status_code
        == 200
    )
    assert reader.get("/documents/" + id + "/download").status_code == 403
    # Revoke source for a global chat and ensure stored answer is hidden, not merely citation chips.
    globalchat = make_test_chat(reader, 2, None)
    response = reader.post(
        "/chats/" + globalchat + "/messages", json={"question": "独特验收节点"}
    ).json()
    assert response["messages"][-1]["citations"]
    admin.patch(f"/libraries/{lib}/members/2", json={"read": False})
    old = reader.get("/chats/" + globalchat).json()["messages"][-1]
    assert (
        old["restricted"]
        and old["citations"] == []
        and "独特验收节点" not in old["content"]
    )
    admin.patch(f"/libraries/{lib}/members/2", json={"read": True, "download": False})
    with DB.begin() as s:
        s.execute(delete(Message).where(Message.chat_id == globalchat))
        s.execute(delete(Chat).where(Chat.id == globalchat))


def test_upload_validation_and_web_ssrf(setup):
    admin, reader, lib = setup
    assert (
        reader.post(
            "/documents/file",
            data={"library_id": lib},
            files={"file": ("bad.exe", b"abc")},
        ).status_code
        == 415
    )
    assert (
        reader.post(
            "/documents/web",
            json={"library_id": lib, "url": "https://127.0.0.1/secret"},
        ).status_code
        == 422
    )
    assert (
        reader.post(
            "/documents/web", json={"library_id": lib, "url": "http://example.com"}
        ).status_code
        == 400
    )
    assert (
        reader.post(
            "/documents/text",
            json={"library_id": 4, "title": "越权", "content": "越权资料"},
        ).status_code
        == 403
    )
    assert reader.post("/spaces/2/chats", json={"library_id": 1}).status_code == 403


def test_original_file_round_trip(setup):
    admin, reader, lib = setup
    payload = "原文件保留验证\n月球｜围绕｜地球\n".encode()
    result = admin.post(
        "/documents/file",
        data={"library_id": lib},
        files={"file": ("原始资料.md", payload, "text/markdown")},
    )
    assert result.status_code == 200, result.text
    id = result.json()["id"]
    try:
        ready = wait_ready(admin, id)
        assert ready["has_original"]
        response = admin.get("/documents/" + id + "/download")
        assert response.status_code == 200 and response.content == payload
    finally:
        from backend.app import ROOT

        with DB() as s:
            d = s.get(Document, id)
            if d and d.storage_key:
                (ROOT / ".runtime" / "uploads" / d.storage_key).unlink(missing_ok=True)


def test_relationship_focus(setup, configured_models):
    admin, reader, lib = setup
    chat = make_test_chat(admin, 1, 1)
    try:
        response = admin.post(
            "/chats/" + chat + "/messages", json={"question": "月球与地球是什么关系？"}
        )
        assert response.status_code == 200, response.text
        import json

        answer = response.json()["messages"][-1]
        assert answer["mode"] == "model"
        context = json.loads(configured_models[-1]["messages"][-1]["content"])
        relations = context["relations"]
        assert any(
            f["source"] == "月球" and f["relation"] == "围绕" and f["target"] == "地球"
            for f in relations
        )
        assert not any(
            f["relation"] == "拥有" and f["target"] == "生命" for f in relations
        )
    finally:
        with DB.begin() as s:
            s.execute(delete(Message).where(Message.chat_id == chat))
            s.execute(delete(Chat).where(Chat.id == chat))
