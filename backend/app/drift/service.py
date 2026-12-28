"""What changed between the last two successful collections of each kind of evidence."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.drift.models import DriftEvent
from app.drift.schemas import DriftOut
from app.evidence import service as evidence
from app.integrity import service as integrity

# Values that move on their own without any setting changing.
VOLATILE = {"as_of", "latest_analysis", "blob_sha"}


def facts(evidence_type: str, normalised: dict[str, Any]) -> dict[str, Any]:
    if evidence_type == "github.dependabot_alerts":
        return {"open_critical_or_high": len(normalised.get("alerts", []))}
    if evidence_type == "github.workflows":
        return {f"uses in {f['path']}": f["uses"] for f in normalised.get("files", [])}
    return {k: v for k, v in normalised.items() if k not in VOLATILE}


def changes(
    evidence_type: str, before: dict[str, Any], after: dict[str, Any]
) -> list[tuple[str, Any, Any]]:
    old, new = facts(evidence_type, before), facts(evidence_type, after)
    return [
        (field, old.get(field), new.get(field))
        for field in sorted(old.keys() | new.keys())
        if old.get(field) != new.get(field)
    ]


def record_fields(e: DriftEvent) -> dict[str, Any]:
    return {
        "id": str(e.id),
        "org_id": str(e.org_id),
        "asset_id": str(e.asset_id),
        "evidence_type": e.evidence_type,
        "field": e.field,
        "before": e.before,
        "after": e.after,
        "before_evidence_id": str(e.before_evidence_id),
        "after_evidence_id": str(e.after_evidence_id),
        "detected_at": e.detected_at.astimezone(UTC).isoformat(timespec="microseconds"),
    }


def _digest(e: DriftEvent) -> str:
    return integrity.sha256_hex(integrity.canonical_json(record_fields(e)))


def detect(
    db: Session,
    org_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    asset_id: uuid.UUID,
    run_id: uuid.UUID,
) -> None:
    """A failed or altered record is never compared: not knowing is not a change."""
    now = datetime.now(UTC)
    for current in evidence.for_run(db, org_id, run_id):
        if current.outcome != "collected" or not current.intact:
            continue
        previous = evidence.previous(db, org_id, asset_id, current)
        if previous is None or not previous.intact:
            continue
        for field, before, after in changes(
            current.evidence_type, previous.normalised, current.normalised
        ):
            event = DriftEvent(
                id=uuid.uuid4(),
                org_id=org_id,
                asset_id=asset_id,
                evidence_type=current.evidence_type,
                field=field,
                before=before,
                after=after,
                before_evidence_id=previous.id,
                after_evidence_id=current.id,
                detected_at=now,
            )
            db.add(event)
            payload = {"drift_id": str(event.id), "drift_sha256": _digest(event)}
            integrity.append(db, org_id, "drift.detected", actor_id, payload)


def recent(db: Session, org_id: uuid.UUID, limit: int) -> list[DriftEvent]:
    query = (
        select(DriftEvent)
        .where(DriftEvent.org_id == org_id)
        .order_by(DriftEvent.detected_at.desc(), DriftEvent.id)
        .limit(limit)
    )
    return list(db.execute(query).scalars())


def listing(
    db: Session, org_id: uuid.UUID, names: dict[uuid.UUID, str], limit: int
) -> list[DriftOut]:
    return [
        DriftOut(asset_name=names.get(e.asset_id, "unknown"), **record_columns(e))
        for e in recent(db, org_id, limit)
    ]


def record_columns(e: DriftEvent) -> dict[str, Any]:
    names = DriftOut.model_fields.keys() - {"asset_name"}
    return {name: getattr(e, name) for name in names}


def digests(db: Session, org_id: uuid.UUID) -> Iterator[tuple[str, str]]:
    query = (
        select(DriftEvent)
        .where(DriftEvent.org_id == org_id)
        .execution_options(yield_per=200, populate_existing=True)
    )
    for e in db.execute(query).scalars():
        yield str(e.id), _digest(e)
