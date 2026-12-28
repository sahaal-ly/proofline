"""Store observations with their hashes, and read them back."""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, defer

from app.evidence.models import Evidence
from app.evidence.schemas import Observation, Outcome
from app.integrity import service as integrity


def record_fields(evidence: Evidence) -> dict[str, Any]:
    """Everything record_sha256 covers."""
    return {
        "org_id": str(evidence.org_id),
        "id": str(evidence.id),
        "run_id": str(evidence.run_id),
        "asset_id": str(evidence.asset_id),
        "evidence_type": evidence.evidence_type,
        "source_uri": evidence.source_uri,
        "collected_at": evidence.collected_at.astimezone(UTC).isoformat(timespec="microseconds"),
        "collector_version": evidence.collector_version,
        "schema_version": evidence.schema_version,
        "http_status": evidence.http_status,
        "outcome": str(evidence.outcome),
        "raw_sha256": evidence.raw_sha256,
        "normalised_sha256": evidence.normalised_sha256,
    }


def add(
    db: Session,
    org_id: uuid.UUID,
    run_id: uuid.UUID,
    asset_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    seen: Observation,
) -> Evidence:
    """Add to the session and the audit chain; the caller commits."""
    evidence = Evidence(
        id=uuid.uuid4(),
        org_id=org_id,
        run_id=run_id,
        asset_id=asset_id,
        evidence_type=seen.evidence_type,
        source_uri=seen.source_uri,
        collected_at=seen.collected_at,
        collector_version=seen.collector_version,
        schema_version=seen.schema_version,
        http_status=seen.http_status,
        outcome=seen.outcome,
        raw_redacted=seen.raw_redacted,
        normalised=seen.normalised,
        raw_sha256=integrity.sha256_hex(seen.raw_redacted),
        normalised_sha256=integrity.sha256_hex(integrity.canonical_json(seen.normalised)),
    )
    evidence.record_sha256 = integrity.sha256_hex(integrity.canonical_json(record_fields(evidence)))
    db.add(evidence)
    integrity.append(
        db,
        org_id,
        "evidence.recorded",
        actor_id,
        {"evidence_id": str(evidence.id), "record_sha256": evidence.record_sha256},
    )
    return evidence


@dataclass(frozen=True)
class Checked:
    id: uuid.UUID
    record_sha256: str
    changed: list[str]  # which parts no longer match their hashes


def _changed(record: Evidence) -> list[str]:
    pairs = (
        ("response", integrity.sha256_hex(record.raw_redacted), record.raw_sha256),
        ("normalised data", _digest(record.normalised), record.normalised_sha256),
        ("record details", _digest(record_fields(record)), record.record_sha256),
    )
    return [name for name, now, stored in pairs if now != stored]


@dataclass(frozen=True)
class RunRecord:
    id: uuid.UUID
    evidence_type: str
    outcome: str
    normalised: dict[str, Any]
    collected_at: datetime
    intact: bool


def for_run(db: Session, org_id: uuid.UUID, run_id: uuid.UUID) -> list[RunRecord]:
    """One run's records as stored, each checked against its own hashes."""
    db.flush()
    query = (
        select(Evidence)
        .where(Evidence.org_id == org_id, Evidence.run_id == run_id)
        .execution_options(populate_existing=True)
    )
    return [
        RunRecord(r.id, r.evidence_type, r.outcome, r.normalised, r.collected_at, not _changed(r))
        for r in db.execute(query).scalars()
    ]


def previous(
    db: Session, org_id: uuid.UUID, asset_id: uuid.UUID, current: RunRecord
) -> RunRecord | None:
    """The last successful record of the same kind before this one."""
    query = (
        select(Evidence)
        .where(
            Evidence.org_id == org_id,
            Evidence.asset_id == asset_id,
            Evidence.evidence_type == current.evidence_type,
            Evidence.outcome == "collected",
            Evidence.collected_at < current.collected_at,
        )
        .order_by(Evidence.collected_at.desc())
        .limit(1)
        .execution_options(populate_existing=True)
    )
    r = db.execute(query).scalar_one_or_none()
    if r is None:
        return None
    return RunRecord(
        r.id, r.evidence_type, r.outcome, r.normalised, r.collected_at, not _changed(r)
    )


def check_all(db: Session, org_id: uuid.UUID) -> Iterator[Checked]:
    """Recompute every record's hashes from what the database holds now."""
    query = (
        select(Evidence)
        .where(Evidence.org_id == org_id)
        .order_by(Evidence.collected_at, Evidence.id)
        .execution_options(yield_per=50, populate_existing=True)
    )
    for record in db.execute(query).scalars():
        yield Checked(record.id, record.record_sha256, _changed(record))


def _digest(value: Any) -> str | None:
    try:
        return integrity.sha256_hex(integrity.canonical_json(value))
    except (ValueError, TypeError):
        return None


def page(
    db: Session,
    org_id: uuid.UUID,
    asset_id: uuid.UUID | None,
    evidence_type: str | None,
    outcome: Outcome | None,
    limit: int,
    offset: int,
) -> tuple[int, list[Evidence]]:
    where = [Evidence.org_id == org_id]
    if asset_id:
        where.append(Evidence.asset_id == asset_id)
    if evidence_type:
        where.append(Evidence.evidence_type == evidence_type)
    if outcome:
        where.append(Evidence.outcome == outcome)
    total = db.execute(select(func.count()).select_from(Evidence).where(*where)).scalar_one()
    query = (
        select(Evidence)
        .where(*where)
        .options(defer(Evidence.raw_redacted), defer(Evidence.normalised))
        .order_by(Evidence.collected_at.desc(), Evidence.id)
        .limit(limit)
        .offset(offset)
    )
    return total, list(db.execute(query).scalars())


def get(db: Session, org_id: uuid.UUID, evidence_id: uuid.UUID) -> Evidence | None:
    query = select(Evidence).where(Evidence.org_id == org_id, Evidence.id == evidence_id)
    return db.execute(query).scalar_one_or_none()
