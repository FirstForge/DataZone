"""Explicit schema migration, initialization, upgrade and account recovery tools."""

import argparse, getpass, json, os, secrets
from sqlalchemy import select, func, delete
from backend.config import ROOT, settings
from backend.db import DB, engine
from backend.models import User, Member, Token
from backend.auth_models import Instance
from backend.security import digest, username, password


def migrate():
    from alembic import command
    from alembic.config import Config

    # Serialize even when operators accidentally start two migration jobs.
    with engine.connect() as conn:
        locked = conn.exec_driver_sql(
            "SELECT GET_LOCK('datazone_schema_upgrade', 180)"
        ).scalar()
        if locked != 1:
            raise RuntimeError("无法取得数据库升级锁")
        try:
            command.upgrade(Config(str(ROOT / "backend/alembic.ini")), "head")
        finally:
            conn.exec_driver_sql("SELECT RELEASE_LOCK('datazone_schema_upgrade')")


def initialize(backup_verified=False):
    settings.validate()
    from sqlalchemy import inspect, text

    with engine.connect() as conn:
        tables = inspect(conn).get_table_names()
        if (
            "users" in tables
            and "instance_state" not in tables
            and conn.execute(text("SELECT COUNT(*) FROM users")).scalar()
            and not backup_verified
        ):
            raise RuntimeError(
                "检测到旧实例，未修改数据库。请先运行 preflight 并备份，在副本演练后使用 init --backup-verified"
            )
    migrate()
    from backend.graph import graph

    with graph.session() as gs:
        gs.run(
            "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (n:Entity) REQUIRE n.id IS UNIQUE"
        ).consume()
    graph.close()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    with DB.begin() as s:
        state = s.scalar(select(Instance).where(Instance.id == 1).with_for_update())
        if settings.demo:
            from backend.demo import seed

            seed()
            state.initialized = True
            return
        if state.initialized:
            print("实例已初始化；现有账号和资料保持不变。")
            return
        if s.scalar(select(func.count()).select_from(User)):
            print("检测到旧演示资料。请先备份，运行 preflight，再运行 convert-legacy。")
            return
        key_file = settings.data_dir / "setup-key"
        if state.setup_hash and key_file.exists():
            print("初始化密钥文件：" + str(key_file))
            return
        raw = secrets.token_urlsafe(40)
        fd = os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(raw + "\n")
        os.chmod(key_file, 0o600)
        state.setup_hash = digest(raw)
        print(
            "首次初始化密钥文件："
            + str(key_file)
            + "；请在本机读取并填入初始化页面，使用后删除该文件。"
        )


def preflight():
    from sqlalchemy import inspect

    inspector = inspect(engine)
    tables = inspector.get_table_names()
    report = {"mode": settings.mode, "data_dir": str(settings.data_dir), "tables": {}}
    with engine.connect() as c:
        for table in (
            "users",
            "spaces",
            "members",
            "documents",
            "chats",
            "messages",
            "model_profiles",
            "search_profiles",
            "use_requests",
        ):
            if table in tables:
                report["tables"][table] = c.exec_driver_sql(
                    "SELECT COUNT(*) FROM " + table
                ).scalar()
        if "alembic_version" in tables:
            report["schema"] = c.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar()
    report["upload_files"] = sum(
        1 for x in settings.upload_dir.glob("*") if x.is_file()
    )
    report["note"] = (
        "此命令只读，不执行升级或账号转换；请在数据库副本上演练后再操作正式实例。"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


def convert(args):
    if not args.backup_verified:
        raise RuntimeError("必须先验证备份及数据库副本演练，再提供 --backup-verified")
    encoded = password(getpass.getpass("为原管理员设置新密码（至少12位）："))
    with DB.begin() as s:
        state = s.scalar(select(Instance).where(Instance.id == 1).with_for_update())
        if not state or state.initialized:
            raise RuntimeError("实例已转换或尚未执行 init")
        admin = s.scalar(select(User).where(User.id == 1).with_for_update())
        if not admin or admin.username:
            raise RuntimeError("找不到待转换的原管理员")
        admin.username = username(args.username)
        admin.password_hash = encoded
        admin.active = True
        admin.instance_admin = True
        for u in s.scalars(select(User).where(User.id != 1)):
            u.active = False
        for m in s.scalars(
            select(Member).where(Member.user_id == 1, Member.role == "admin")
        ):
            m.role = "owner"
        s.execute(delete(Token))
        state.initialized = True
        state.setup_hash = ""
    print(
        "转换完成；用户编号、资料归属和模型引用均保留，其他旧账号等待团队所有者邀请认领。"
    )


def recover(args):
    encoded = password(getpass.getpass("设置新密码（至少12位）："))
    with DB.begin() as s:
        u = s.scalar(
            select(User)
            .where(User.username == username(args.username))
            .with_for_update()
        )
        if not u or not u.instance_admin:
            raise RuntimeError("仅能通过此命令恢复现有实例管理员")
        u.password_hash = encoded
        u.active = True
        s.execute(delete(Token).where(Token.user_id == u.id))
        from backend.auth_models import OneTimeToken

        for link in s.scalars(select(OneTimeToken).where(OneTimeToken.user_id == u.id)):
            link.revoked = True
    print("密码已更新，原有会话和恢复链接已失效。")


def export_secrets():
    # Explicit one-way copy while the original OS credential backend is available.
    from backend import secret_store
    from backend.model_config import ModelProfile
    from backend.search import SearchProfile

    if settings.secret_backend != "keyring" or not settings.master_key_file:
        raise RuntimeError("请使用本机 keyring 后端，并指定迁移目标主密钥文件")
    cipher = secret_store.cipher()
    with DB() as s:
        refs = set(s.scalars(select(ModelProfile.secret_ref))) | set(
            s.scalars(select(SearchProfile.secret_ref))
        )
        for ref in refs - {""}:
            value = secret_store.get(ref)
            if not value:
                raise RuntimeError("部分凭据不可读取；未删除任何原凭据")
            secret_store.encrypted_put(ref, value, cipher)
    print(
        "凭据已复制为加密文件，原钥匙串内容未删除。备份 encrypted-secrets 并单独保存主密钥。"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in ("migrate", "preflight", "export-secrets"):
        sub.add_parser(cmd)
    c = sub.add_parser("init")
    c.add_argument("--backup-verified", action="store_true")
    c = sub.add_parser("convert-legacy")
    c.add_argument("--username", required=True)
    c.add_argument("--backup-verified", action="store_true")
    c = sub.add_parser("recover-admin")
    c.add_argument("--username", required=True)
    args = parser.parse_args()
    try:
        if args.command == "init":
            initialize(backup_verified=args.backup_verified)
        elif args.command == "migrate":
            migrate()
        elif args.command == "preflight":
            preflight()
        elif args.command == "convert-legacy":
            convert(args)
        elif args.command == "recover-admin":
            recover(args)
        elif args.command == "export-secrets":
            export_secrets()
    except Exception as e:
        parser.exit(1, "维护操作失败：" + str(e) + "\n")


if __name__ == "__main__":
    main()
