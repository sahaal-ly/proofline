"""Judge one collection run, keep the results, and report the current state."""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.controls.catalog import CONTROLS, Control
from app.controls.models import Evaluation
from app.controls.rules import IMPLEMENTED, Result, Status
from app.controls.schemas import AssetRef, ControlOut, ResultOut
from app.evidence import service as evidence
from app.integrity import service as integrity

MAX_AGE = timedelta(hours=24)
# Worst first: the status of a control across repositories is the first one present.
PRECEDENCE = (Status.FAIL, Status.NEEDS_REVIEW, Status.STALE, Status.NOT_TESTED, Status.PASS)
TOKEN_ONLY = {"PL-GH-05", "PL-GH-06", "PL-GH-07", "PL-GH-08", "PL-GH-09"}


def judge(control: Control, records: list[evidence.RunRecord]) -> tuple[Result, list[str]]:
    """Fail closed: anything missing, unsuccessful or altered means NOT_TESTED."""
    needed, optional, rule = IMPLEMENTED[control.id]
    by_type = {r.evidence_type: r for r in records}
    cited = [by_type[t] for t in (*needed, *optional) if t in by_type]
    ids = [str(r.id) for r in cited]

    def untested(reason: str) -> tuple[Result, list[str]]:
        return Result(Status.NOT_TESTED, reason), ids

    for record in cited:
        if not record.intact:
            return untested(f"{record.evidence_type} fails its hash check.")
    repository = next((r for r in records if r.evidence_type == "github.repository"), None)
    if repository and repository.outcome != "collected":
        # Nothing else was asked for, so do not blame a missing token.
        outcome = repository.outcome.replace("_", " ")
        return untested(f"The repository could not be read: {outcome}. Check its name.")
    for evidence_type in needed:
        found = by_type.get(evidence_type)
        if found is None:
            hint = " Connect a GitHub token." if control.id in TOKEN_ONLY else ""
            return untested(f"{evidence_type} was not collected.{hint}")
        if found.outcome != "collected":
            outcome = found.outcome.replace("_", " ")
            return untested(f"{evidence_type} could not be read: {outcome}.")
    usable = [r for r in cited if r.outcome == "collected"]
    try:
        return rule({r.evidence_type: r.normalised for r in usable}), ids
    except (KeyError, TypeError, AttributeError, ValueError):
        return Result(Status.NOT_TESTED, "The evidence is not in the expected form."), ids


def record_fields(e: Evaluation) -> dict[str, object]:
    """Everything the chained hash of an evaluation covers."""
    collected = e.evidence_collected_at
    return {
        "id": str(e.id),
        "org_id": str(e.org_id),
        "asset_id": str(e.asset_id),
        "run_id": str(e.run_id),
        "control_id": e.control_id,
        "rule_version": e.rule_version,
        "status": e.status,
        "reason": e.reason,
        "evidence_ids": e.evidence_ids,
        "evidence_collected_at": collected.astimezone(UTC).isoformat(timespec="microseconds")
        if collected
        else None,
        "evaluated_at": e.evaluated_at.astimezone(UTC).isoformat(timespec="microseconds"),
    }


def _digest(e: Evaluation) -> str:
    return integrity.sha256_hex(integrity.canonical_json(record_fields(e)))


def evaluate_run(
    db: Session,
    org_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    asset_id: uuid.UUID,
    run_id: uuid.UUID,
) -> list[tuple[str, str]]:
    """Add one evaluation per control to the session; the caller commits."""
    records = evidence.for_run(db, org_id, run_id)
    now = datetime.now(UTC)
    results = []
    for control in CONTROLS:
        result, ids = judge(control, records)
        times = [r.collected_at for r in records if str(r.id) in ids]
        evaluation = Evaluation(
            id=uuid.uuid4(),
            org_id=org_id,
            asset_id=asset_id,
            run_id=run_id,
            control_id=control.id,
            rule_version=control.rule_version,
            status=result.status,
            reason=result.reason,
            evidence_ids=ids,
            evidence_collected_at=min(times, default=None),
            evaluated_at=now,
        )
        db.add(evaluation)
        payload = {"evaluation_id": str(evaluation.id), "evaluation_sha256": _digest(evaluation)}
        integrity.append(db, org_id, "evaluation.recorded", actor_id, payload)
        results.append((control.id, str(result.status)))
    return results


def digests(db: Session, org_id: uuid.UUID) -> Iterator[tuple[str, str]]:
    """(id, hash of what is stored now) for verification."""
    query = (
        select(Evaluation)
        .where(Evaluation.org_id == org_id)
        .execution_options(yield_per=200, populate_existing=True)
    )
    for e in db.execute(query).scalars():
        yield str(e.id), _digest(e)


@dataclass(frozen=True)
class Current:
    status: str
    last_determinate_status: str | None


def current(evaluation: Evaluation, now: datetime) -> Current:
    """Staleness depends on when you look, so it is worked out on reading."""
    collected = evaluation.evidence_collected_at
    if collected is None or now - collected <= MAX_AGE:
        return Current(evaluation.status, None)
    last = evaluation.status if evaluation.status != Status.NOT_TESTED else None
    return Current(Status.STALE, last)


def worst(statuses: list[str]) -> str:
    return next((s for s in PRECEDENCE if s in statuses), Status.NOT_TESTED)


def overview(db: Session, org_id: uuid.UUID, assets: list[AssetRef]) -> list[ControlOut]:
    query = (
        select(Evaluation)
        .where(Evaluation.org_id == org_id)
        .ext(distinct_on(Evaluation.asset_id, Evaluation.control_id))
        .order_by(Evaluation.asset_id, Evaluation.control_id, Evaluation.evaluated_at.desc())
    )
    latest = {(e.asset_id, e.control_id): e for e in db.execute(query).scalars()}
    now = datetime.now(UTC)
    out = []
    for control in CONTROLS:
        results = []
        for asset in assets:
            found = latest.get((asset.id, control.id))
            state = current(found, now) if found else Current(Status.NOT_TESTED, None)
            results.append(
                ResultOut(
                    asset_id=asset.id,
                    asset_name=asset.name,
                    status=state.status,
                    last_determinate_status=state.last_determinate_status,
                    reason=found.reason if found else "Not evaluated yet. Collect evidence.",
                    evaluated_at=found.evaluated_at if found else None,
                    evidence_ids=found.evidence_ids if found else [],
                )
            )
        out.append(
            ControlOut(
                id=control.id,
                title=control.title,
                iso_refs=list(control.iso_refs),
                severity=control.severity,
                remediation=control.remediation,
                business_impact=control.business_impact,
                status=worst([r.status for r in results]),
                results=results,
            )
        )
    return out
