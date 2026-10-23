"""Instance state, one-time credentials and shared login throttling."""

from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, ForeignKey
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import Mapped, mapped_column
from backend.db import Base


class Instance(Base):
    __tablename__ = "instance_state"
    id: Mapped[int] = mapped_column(primary_key=True)
    initialized: Mapped[bool] = mapped_column(default=False)
    setup_hash: Mapped[str] = mapped_column(String(64), default="")


class OneTimeToken(Base):
    __tablename__ = "account_links"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))
    space_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("spaces.id"), nullable=True
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    role: Mapped[str] = mapped_column(String(20), default="reader")
    expires: Mapped[datetime] = mapped_column(DATETIME(fsp=6))
    consumed: Mapped[bool] = mapped_column(default=False)
    revoked: Mapped[bool] = mapped_column(default=False)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)
    window: Mapped[datetime] = mapped_column(DATETIME(fsp=6), default=datetime.utcnow)
