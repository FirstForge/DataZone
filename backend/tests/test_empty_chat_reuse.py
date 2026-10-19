"""Exercise the real create endpoint in an isolated library, including parallel clicks."""

from concurrent.futures import ThreadPoolExecutor
import httpx
import pytest
from sqlalchemy import delete, select
from backend.app import DB, Library, Chat, Message, uid


@pytest.fixture
def isolated():
    c = httpx.Client(base_url="http://127.0.0.1:18765/api", timeout=30)
    c.headers["Authorization"] = (
        "Bearer " + c.post("/auth/demo", json={"user_id": 1}).json()["token"]
    )
    lib = c.post("/spaces/1/libraries", json={"name": "空会话复用验收"}).json()["id"]
    yield c, lib
    with DB.begin() as s:
        ids = list(s.scalars(select(Chat.id).where(Chat.library_id == lib)))
        s.execute(delete(Message).where(Message.chat_id.in_(ids)))
        s.execute(delete(Chat).where(Chat.id.in_(ids)))
        s.execute(delete(Library).where(Library.id == lib))
    c.close()


def create(c, lib):
    r = c.post("/spaces/1/chats", json={"library_id": lib})
    r.raise_for_status()
    return r.json()["id"]


def test_empty_chat_reused_until_it_has_messages(isolated):
    c, lib = isolated
    first = create(c, lib)
    assert create(c, lib) == first
    # Renaming an empty chat does not give it a conversation history.
    c.patch("/chats/" + first, json={"title": "已命名但尚未提问"}).raise_for_status()
    assert create(c, lib) == first
    with DB.begin() as s:
        s.add(
            Message(
                id=uid(), chat_id=first, role="user", content="已经说过话", citations=[]
            )
        )
    second = create(c, lib)
    assert second != first
    assert create(c, lib) == second
    c.patch("/chats/" + second, json={"archived": True}).raise_for_status()
    assert create(c, lib) not in [first, second]


def test_parallel_new_chat_clicks_only_create_one(isolated):
    c, lib = isolated
    with ThreadPoolExecutor(max_workers=8) as pool:
        ids = list(pool.map(lambda _: create(c, lib), range(8)))
    assert len(set(ids)) == 1


def test_reuse_is_scoped_to_owner_and_library(isolated):
    from backend.app import Access

    c, personal_lib = isolated
    personal = create(c, personal_lib)
    lib = c.post("/spaces/2/libraries", json={"name": "复用权限隔离验收"}).json()["id"]
    reader = httpx.Client(base_url="http://127.0.0.1:18765/api", timeout=30)
    reader.headers["Authorization"] = (
        "Bearer " + reader.post("/auth/demo", json={"user_id": 2}).json()["token"]
    )
    try:
        c.patch(
            f"/libraries/{lib}/members/2", json={"read": True, "download": False}
        ).raise_for_status()

        def scoped(client):
            r = client.post("/spaces/2/chats", json={"library_id": lib})
            r.raise_for_status()
            return r.json()["id"]

        admin_id = scoped(c)
        reader_id = scoped(reader)
        assert len({personal, admin_id, reader_id}) == 3
        assert scoped(c) == admin_id and scoped(reader) == reader_id
        assert (
            reader.post(
                "/spaces/1/chats", json={"library_id": personal_lib}
            ).status_code
            == 403
        )
    finally:
        reader.close()
        with DB.begin() as s:
            s.execute(delete(Chat).where(Chat.library_id == lib))
            s.execute(delete(Access).where(Access.library_id == lib))
            s.execute(delete(Library).where(Library.id == lib))
