"""Real persistence for own-chat rename, pin, archive, restore and deletion."""

import httpx
import pytest
from sqlalchemy import delete, select
from backend.app import DB, Chat, Message, uid


@pytest.fixture
def clients():
    users = []
    created = []
    for id in [1, 2]:
        c = httpx.Client(base_url="http://127.0.0.1:18765/api", timeout=30)
        c.headers["Authorization"] = (
            "Bearer " + c.post("/auth/demo", json={"user_id": id}).json()["token"]
        )
        users.append(c)
    yield *users, created
    with DB.begin() as s:
        s.execute(delete(Message).where(Message.chat_id.in_(created)))
        s.execute(delete(Chat).where(Chat.id.in_(created)))
    for c in users:
        c.close()


def create(c, created, space=1, library=1):
    from backend.tests.conftest import make_test_chat

    id = make_test_chat(c, space, library)
    created.append(id)
    return id


def test_lifecycle_and_permanent_message_deletion(clients):
    admin, reader, created = clients
    older = create(admin, created)
    newer = create(admin, created)
    before = admin.get("/spaces/1/overview").json()["documents"]
    m = uid()
    with DB.begin() as s:
        s.add(
            Message(
                id=m,
                chat_id=older,
                role="user",
                content="归档必须保留的消息",
                citations=[],
            )
        )
    result = admin.patch(
        f"/chats/{older}", json={"title": "新的会话名称", "pinned": True}
    )
    assert result.status_code == 200 and result.json()["pinned"]
    listing = admin.get("/spaces/1/overview").json()["chats"]
    assert next(i for i, c in enumerate(listing) if c["id"] == older) < next(
        i for i, c in enumerate(listing) if c["id"] == newer
    )
    assert admin.get(f"/chats/{older}").json()["title"] == "新的会话名称"
    assert admin.patch(f"/chats/{older}", json={"title": "   "}).status_code == 422
    assert (
        admin.patch(f"/chats/{older}", json={"archived": True}).json()["pinned"]
        is False
    )
    assert older not in [
        c["id"] for c in admin.get("/spaces/1/overview").json()["chats"]
    ]
    archive = admin.get("/spaces/1/archived-chats").json()
    assert any(c["id"] == older and c["archived"] for c in archive)
    assert (
        admin.get(f"/chats/{older}").json()["messages"][0]["content"]
        == "归档必须保留的消息"
    )
    assert (
        admin.post(
            f"/chats/{older}/messages", json={"question": "归档后不可发送"}
        ).status_code
        == 409
    )
    assert admin.patch(f"/chats/{older}", json={"pinned": True}).status_code == 409
    assert admin.patch(f"/chats/{older}", json={"archived": False}).status_code == 200
    assert older in [c["id"] for c in admin.get("/spaces/1/overview").json()["chats"]]
    # Delete from the archive too; messages are removed in the same transaction.
    admin.patch(f"/chats/{older}", json={"archived": True}).raise_for_status()
    assert admin.delete(f"/chats/{older}").status_code == 200
    assert admin.get(f"/chats/{older}").status_code == 404
    with DB() as s:
        assert s.scalar(select(Message).where(Message.id == m)) is None
    assert [d["id"] for d in admin.get("/spaces/1/overview").json()["documents"]] == [
        d["id"] for d in before
    ]


def test_owner_and_space_isolation(clients):
    admin, reader, created = clients
    id = create(reader, created, space=2, library=2)
    for payload in [{"title": "越权修改"}, {"pinned": True}, {"archived": True}]:
        assert admin.patch(f"/chats/{id}", json=payload).status_code == 404
    assert admin.delete(f"/chats/{id}").status_code == 404
    reader.patch(f"/chats/{id}", json={"archived": True}).raise_for_status()
    assert id in [c["id"] for c in reader.get("/spaces/2/archived-chats").json()]
    assert id not in [c["id"] for c in admin.get("/spaces/2/archived-chats").json()]
    assert reader.get("/spaces/1/archived-chats").status_code == 403
    assert reader.patch(f"/chats/{id}", json={"archived": False}).status_code == 200
