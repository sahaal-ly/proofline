import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Evidence(Base):
    __tablename__ = "evidence"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    org_id: Mapped[uuid.UUID]
    run_id: Mapped[uuid.UUID]
    asset_id: Mapped[uuid.UUID]
    evidence_type: Mapped[str]
    source_uri: Mapped[str]
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    collector_version: Mapped[str]
    schema_version: Mapped[int]
    http_status: Mapped[int | None]
    outcome: Mapped[str]
    raw_redacted: Mapped[bytes]
    normalised: Mapped[dict[str, Any]] = mapped_column(JSONB)
    raw_sha256: Mapped[str]
    normalised_sha256: Mapped[str]
    record_sha256: Mapped[str]
