"""Store observations with their hashes, and read them back."""

import uuid
from datetime import UTC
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
    db: Session, org_id: uuid.UUID, run_id: uuid.UUID, asset_id: uuid.UUID, seen: Observation
) -> Evidence:
    """Add to the session; the caller commits."""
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
    return evidence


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
