"""Shared database registry independent of the HTTP application import order."""

import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
engine = create_engine(
    f"mysql+pymysql://datazone:{os.environ['MYSQL_PASSWORD']}@127.0.0.1:13306/datazone?charset=utf8mb4",
    pool_pre_ping=True,
    pool_recycle=1800,
    isolation_level="READ COMMITTED",
    connect_args={
        "ssl": {"ca": str(ROOT / ".runtime/mysql-ca.pem"), "check_hostname": False}
    },
)
DB = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass
