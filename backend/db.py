"""Shared database registry independent of HTTP application import order."""

import os
from sqlalchemy import create_engine, URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from backend.config import ROOT, settings

url = settings.database_url or URL.create(
    "mysql+pymysql",
    username="datazone",
    password=os.getenv("MYSQL_PASSWORD", ""),
    host="127.0.0.1",
    port=13306,
    database="datazone",
    query={"charset": "utf8mb4"},
)
kwargs = dict(pool_pre_ping=True, pool_recycle=1800)
if not str(url).startswith("sqlite"):
    ca = settings.mysql_ca or (
        str(ROOT / ".runtime/mysql-ca.pem") if not settings.database_url else ""
    )
    kwargs.update(
        isolation_level="READ COMMITTED",
        connect_args={"ssl": {"ca": ca, "check_hostname": False}} if ca else {},
    )
engine = create_engine(url, **kwargs)
DB = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass
