import uuid
from datetime import datetime

from pydantic import BaseModel


class AssetRef(BaseModel):
    id: uuid.UUID
    name: str


class ResultOut(BaseModel):
    asset_id: uuid.UUID
    asset_name: str
    status: str
    # Set only when status is STALE_EVIDENCE: what the old evidence showed.
    last_determinate_status: str | None
    reason: str
    evaluated_at: datetime | None
    evidence_ids: list[str]


class ControlOut(BaseModel):
    id: str
    title: str
    iso_refs: list[str]
    severity: str
    remediation: str
    business_impact: str
    status: str
    results: list[ResultOut]
