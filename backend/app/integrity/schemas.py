from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class CheckpointData(BaseModel):
    format: str = Field(max_length=40)
    org_id: str = Field(max_length=36)
    seq: int = Field(ge=1)
    head_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    signed_at: str = Field(max_length=40)
    key_id: str = Field(max_length=16)
    public_key: str = Field(pattern=r"^[0-9a-f]{64}$")
    signature: str = Field(pattern=r"^[0-9a-f]{128}$")


class VerifyRequest(BaseModel):
    checkpoint: CheckpointData | None = None


class ProblemOut(BaseModel):
    kind: str
    detail: str
    seq: int | None
    evidence_id: str | None


class Report(BaseModel):
    ok: bool
    verified_at: datetime
    entries: int
    evidence_records: int
    evaluations: int
    stored_checkpoints: int
    # Highest position covered by the checkpoint the caller supplied, if it passed.
    anchored_to: int | None
    problem_count: int
    problems: list[ProblemOut]


class Signing(BaseModel):
    available: bool
    public_key: str | None
    key_id: str | None


class IntegrityOut(BaseModel):
    entries: int
    head_hash: str | None
    signing: Signing
    checkpoints: list[CheckpointData]


class ChainExport(BaseModel):
    format: str
    org_id: str
    entries: list[dict[str, Any]]


class ActivityOut(BaseModel):
    seq: int
    event_type: str
    occurred_at: str
    automatic: bool
