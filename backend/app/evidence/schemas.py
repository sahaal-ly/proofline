import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict


class Outcome(StrEnum):
    COLLECTED = "collected"
    NOT_FOUND = "not_found"
    FORBIDDEN = "forbidden"
    RATE_LIMITED = "rate_limited"
    MOVED = "moved"
    ERROR = "error"


@dataclass(frozen=True)
class Observation:
    """What a collector saw, already redacted."""

    evidence_type: str
    source_uri: str
    collected_at: datetime
    collector_version: str
    schema_version: int
    http_status: int | None
    outcome: Outcome
    raw_redacted: bytes
    normalised: dict[str, Any]


class EvidenceSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    asset_id: uuid.UUID
    evidence_type: str
    collected_at: datetime
    outcome: Outcome
    http_status: int | None
    record_sha256: str


class EvidenceDetail(EvidenceSummary):
    run_id: uuid.UUID
    source_uri: str
    collector_version: str
    schema_version: int
    normalised: dict[str, Any]
    raw_redacted: str
    raw_sha256: str
    normalised_sha256: str


class EvidencePage(BaseModel):
    total: int
    items: list[EvidenceSummary]
