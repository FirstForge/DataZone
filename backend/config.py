"""Validated instance configuration, shared by API, worker and maintenance tools."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    mode: str = os.getenv("DATAZONE_MODE", "development")
    public_url: str = os.getenv("DATAZONE_PUBLIC_URL", "http://127.0.0.1:15173").rstrip(
        "/"
    )
    data_dir: Path = Path(os.getenv("DATAZONE_DATA_DIR", str(ROOT / ".runtime/data")))
    database_url: str = field(
        default_factory=lambda: os.getenv("DATAZONE_DATABASE_URL", ""), repr=False
    )
    mysql_ca: str = os.getenv("DATAZONE_MYSQL_CA", "")
    neo4j_url: str = os.getenv("DATAZONE_NEO4J_URL", "bolt://127.0.0.1:17687")
    neo4j_user: str = os.getenv("DATAZONE_NEO4J_USER", "neo4j")
    neo4j_password: str = field(
        default_factory=lambda: os.getenv("NEO4J_PASSWORD", ""), repr=False
    )
    secret_backend: str = os.getenv("DATAZONE_SECRET_BACKEND", "keyring")
    master_key_file: str = os.getenv("DATAZONE_MASTER_KEY_FILE", "")
    embedded_worker: bool = os.getenv("DATAZONE_EMBEDDED_WORKER", "0") == "1"

    @property
    def demo(self):
        return self.mode == "demo"

    @property
    def secure_cookie(self):
        return self.public_url.startswith("https://")

    @property
    def upload_dir(self):
        # Preserve the existing local upload location during upgrade.
        default = ROOT / ".runtime/uploads"
        return (
            self.data_dir / "uploads" if "DATAZONE_DATA_DIR" in os.environ else default
        )

    def validate(self):
        if self.mode not in ("development", "demo", "production", "test"):
            raise ValueError(
                "DATAZONE_MODE 必须为 development、demo、production 或 test"
            )
        u = urlsplit(self.public_url)
        if (
            not u.hostname
            or u.path not in ("", "/")
            or u.query
            or u.fragment
            or u.username
        ):
            raise ValueError("公开地址必须是没有路径、密码、参数或片段的服务器地址")
        if u.scheme != "https" and not (
            u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost", "::1")
        ):
            raise ValueError("正式访问地址必须使用 HTTPS；仅本机开发允许 HTTP")
        if not self.database_url and not os.getenv("MYSQL_PASSWORD"):
            raise ValueError("缺少数据库连接配置")
        if self.mode == "production" and not self.database_url:
            raise ValueError("正式环境必须显式配置 DATAZONE_DATABASE_URL")
        if not self.neo4j_password:
            raise ValueError("缺少 NEO4J_PASSWORD")
        from sqlalchemy.engine import make_url

        demo_database = (
            make_url(self.database_url).database if self.database_url else ""
        )
        if self.demo and (
            "demo" not in self.data_dir.name.lower()
            or "demo" not in demo_database.lower()
            or not os.getenv("DATAZONE_NEO4J_URL")
        ):
            raise ValueError("演示模式必须使用名称包含 demo 的独立数据库与数据目录")
        if self.secret_backend not in ("keyring", "encrypted"):
            raise ValueError("凭据后端必须为 keyring 或 encrypted")
        if self.mode == "production" and self.secret_backend != "encrypted":
            raise ValueError("服务器模式必须配置加密凭据存储")
        if self.secret_backend == "encrypted":
            if not self.master_key_file:
                raise ValueError("加密凭据存储缺少主密钥文件")
            from backend.secret_store import cipher

            cipher()


settings = Settings()
