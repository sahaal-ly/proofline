import uuid
from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Evaluation(Base):
    __tablename__ = "evaluations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    org_id: Mapped[uuid.UUID]
    asset_id: Mapped[uuid.UUID]
    run_id: Mapped[uuid.UUID]
    control_id: Mapped[str]
    rule_version: Mapped[int]
    status: Mapped[str]
    reason: Mapped[str]
    evidence_ids: Mapped[list[str]] = mapped_column(JSONB)
    evidence_collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
