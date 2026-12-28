import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class DriftEvent(Base):
    __tablename__ = "drift_events"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    org_id: Mapped[uuid.UUID]
    asset_id: Mapped[uuid.UUID]
    evidence_type: Mapped[str]
    field: Mapped[str]
    before: Mapped[Any] = mapped_column(JSONB)
    after: Mapped[Any] = mapped_column(JSONB)
    before_evidence_id: Mapped[uuid.UUID]
    after_evidence_id: Mapped[uuid.UUID]
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
