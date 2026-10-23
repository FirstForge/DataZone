"""Upgrade a v5 snapshot, preserving ownership and disabling legacy identities."""

from types import SimpleNamespace
import json
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text, select
from backend.config import settings, ROOT
from backend.db import DB, engine
from backend.models import User, Member, Document, Chat, Token
from backend.auth_models import Instance
from backend import manage
from backend.auth import current
from backend.security import digest
from fastapi import HTTPException
from starlette.requests import Request as HTTPRequest


def test_legacy_snapshot_upgrade_preserves_data_and_requires_explicit_conversion(
    monkeypatch,
):
    assert "legacy_test" in settings.database_url
    legacy_digest = digest("legacy-test-session")
    cfg = Config(str(ROOT / "backend/alembic.ini"))
    command.upgrade(cfg, "0005_model_catalog_search")
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO users(id,name,plan,settings) VALUES(1,'原管理员','Plus','{}'),(2,'原员工','Free','{}')"
            )
        )
        c.execute(
            text(
                "INSERT INTO spaces(id,name,kind) VALUES(1,'个人','personal'),(2,'旧团队','enterprise')"
            )
        )
        c.execute(
            text(
                "INSERT INTO members(id,user_id,space_id,role) VALUES(1,1,1,'admin'),(2,1,2,'admin'),(3,2,2,'reader')"
            )
        )
        c.execute(
            text(
                "INSERT INTO libraries(id,space_id,name,description) VALUES(1,2,'旧资料库','保留')"
            )
        )
        c.execute(
            text(
                "INSERT INTO documents(id,library_id,uploader_id,title,content,source_url,filename,storage_key,kind,status,error,created) VALUES('legacy-doc',1,2,'原始资料','不能丢失的正文','','','','文字','ready','',UTC_TIMESTAMP())"
            )
        )
        c.execute(
            text(
                "INSERT INTO chats(id,user_id,space_id,library_id,title,created,pinned,archived) VALUES('legacy-chat',2,2,1,'私人会话',UTC_TIMESTAMP(),0,0)"
            )
        )
        c.execute(
            text(
                "INSERT INTO sessions(id,user_id,expires) VALUES(:id,1,DATE_ADD(UTC_TIMESTAMP(), INTERVAL 7 DAY))"
            ),
            {"id": legacy_digest},
        )
        c.execute(
            text(
                "INSERT INTO model_profiles(id,space_id,config,secret_ref) VALUES('legacy-model',2,:config,'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb')"
            ),
            {
                "config": json.dumps(
                    {
                        "name": "原模型",
                        "base_url": "https://example.com",
                        "model": "test",
                    }
                )
            },
        )
    manage.preflight()
    with pytest.raises(RuntimeError, match="未修改数据库"):
        manage.initialize()
    with engine.connect() as conn:
        assert (
            conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
            == "0005_model_catalog_search"
        )
    manage.initialize(backup_verified=True)  # Explicitly upgrade the verified snapshot.
    with DB() as s:
        assert not s.get(Instance, 1).initialized
        assert s.get(User, 1).username is None
        assert s.get(Token, legacy_digest)
        request = HTTPRequest(
            {
                "type": "http",
                "headers": [(b"cookie", b"datazone_session=legacy-test-session")],
            }
        )
        with pytest.raises(HTTPException) as rejected:
            current(request, s)
        assert rejected.value.status_code == 401
    monkeypatch.setattr(manage.getpass, "getpass", lambda _: "converted-test-password")
    manage.convert(SimpleNamespace(username="legacy-owner", backup_verified=True))
    with DB() as s:
        assert s.get(Instance, 1).initialized
        assert (
            s.get(User, 1).username == "legacy-owner" and s.get(User, 1).instance_admin
        )
        assert not s.get(User, 2).active
        assert s.get(Document, "legacy-doc").content == "不能丢失的正文"
        assert s.get(Document, "legacy-doc").uploader_id == 2
        assert s.get(Chat, "legacy-chat").user_id == 2
        assert not s.get(Token, legacy_digest)
        assert (
            s.scalar(
                select(Member).where(Member.user_id == 1, Member.space_id == 2)
            ).role
            == "owner"
        )
        assert (
            s.execute(
                text("SELECT secret_ref FROM model_profiles WHERE id='legacy-model'")
            ).scalar()
            == "b" * 32
        )
