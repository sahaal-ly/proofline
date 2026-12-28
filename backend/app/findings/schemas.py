import uuid
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class FindingStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    ACCEPTED = "accepted"
    RESOLVED = "resolved"


class FindingUpdate(BaseModel):
    status: FindingStatus
    note: str = Field(default="", max_length=500)


class FindingOut(BaseModel):
    id: uuid.UUID
    asset_id: uuid.UUID
    asset_name: str
    control_id: str
    title: str
    severity: str
    business_impact: str
    remediation: str
    status: FindingStatus
    note: str
    # The latest result and why; a finding stays open while the control cannot be tested.
    current_result: str
    reason: str
    evidence_ids: list[str]
    opened_at: datetime
    updated_at: datetime
