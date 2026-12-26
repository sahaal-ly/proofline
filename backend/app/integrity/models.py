import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class ChainHead(Base):
    __tablename__ = "audit_chain_heads"

    org_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    seq: Mapped[int] = mapped_column(BigInteger)
    head_hash: Mapped[str]


class AuditEntry(Base):
    __tablename__ = "audit_entries"

    org_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    seq: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    prev_hash: Mapped[str]
    event_type: Mapped[str]
    actor: Mapped[str | None]
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    payload_sha256: Mapped[str]
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    entry_hash: Mapped[str]


class Checkpoint(Base):
    __tablename__ = "checkpoints"

    org_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    seq: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    key_id: Mapped[str] = mapped_column(primary_key=True)
    head_hash: Mapped[str]
    signed_at: Mapped[str]
    public_key: Mapped[str]
    signature: Mapped[str]
