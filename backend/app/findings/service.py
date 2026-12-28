"""A finding is a control that failed. Only new evidence can resolve it."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.controls import service as controls
from app.controls.schemas import AssetRef
from app.findings.models import Finding
from app.findings.schemas import FindingOut, FindingStatus
from app.integrity import service as integrity


class Unknown(Exception):
    pass


class NotAllowed(Exception):
    pass


def _chain(db: Session, finding: Finding, actor_id: uuid.UUID | None) -> None:
    payload = {**fingerprint(finding), "note": finding.note}
    integrity.append(db, finding.org_id, "finding.changed", actor_id, payload)


def fingerprint(finding: Finding) -> dict[str, str]:
    return {
        "finding_id": str(finding.id),
        "asset_id": str(finding.asset_id),
        "control_id": finding.control_id,
        "status": finding.status,
    }


def apply(
    db: Session,
    org_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    asset_id: uuid.UUID,
    results: list[tuple[str, str]],
) -> None:
    """FAIL opens a finding, PASS resolves it. Anything uncertain changes nothing."""
    query = select(Finding).where(
        Finding.org_id == org_id,
        Finding.asset_id == asset_id,
        Finding.status != FindingStatus.RESOLVED,
    )
    active = {f.control_id: f for f in db.execute(query.with_for_update()).scalars()}
    now = datetime.now(UTC)
    for control_id, status in results:
        finding = active.get(control_id)
        if status == "FAIL" and finding is None:
            finding = Finding(
                id=uuid.uuid4(),
                org_id=org_id,
                asset_id=asset_id,
                control_id=control_id,
                status=FindingStatus.OPEN,
                note="",
                opened_at=now,
                updated_at=now,
            )
            db.add(finding)
        elif status == "PASS" and finding is not None:
            finding.status, finding.updated_at = FindingStatus.RESOLVED, now
            finding.note = "Newer evidence passes the control."
        else:
            continue
        _chain(db, finding, actor_id)


def set_status(
    db: Session,
    org_id: uuid.UUID,
    actor_id: uuid.UUID,
    finding_id: uuid.UUID,
    status: FindingStatus,
    note: str,
) -> None:
    query = select(Finding).where(Finding.org_id == org_id, Finding.id == finding_id)
    finding = db.execute(query.with_for_update()).scalar_one_or_none()
    if finding is None:
        raise Unknown
    if FindingStatus.RESOLVED in (status, finding.status):
        raise NotAllowed("only new evidence resolves a finding, and a resolved one is closed")
    if status == FindingStatus.ACCEPTED and not note.strip():
        raise NotAllowed("say why the risk is accepted")
    finding.status, finding.note, finding.updated_at = status, note.strip(), datetime.now(UTC)
    _chain(db, finding, actor_id)
    db.commit()


def all_for(db: Session, org_id: uuid.UUID) -> list[Finding]:
    query = (
        select(Finding)
        .where(Finding.org_id == org_id)
        .order_by(Finding.opened_at.desc(), Finding.control_id)
        .execution_options(populate_existing=True)
    )
    return list(db.execute(query).scalars())


SEVERITY_ORDER = ("critical", "high", "medium", "low")


def listing(db: Session, org_id: uuid.UUID, assets: list[AssetRef]) -> list[FindingOut]:
    names = {a.id: a.name for a in assets}
    by_control = {c.id: c for c in controls.overview(db, org_id, assets)}
    out = []
    for finding in all_for(db, org_id):
        control = by_control[finding.control_id]
        result = next((r for r in control.results if r.asset_id == finding.asset_id), None)
        out.append(
            FindingOut(
                id=finding.id,
                asset_id=finding.asset_id,
                asset_name=names.get(finding.asset_id, "unknown"),
                control_id=finding.control_id,
                title=control.title,
                severity=control.severity,
                business_impact=control.business_impact,
                remediation=control.remediation,
                status=FindingStatus(finding.status),
                note=finding.note,
                current_result=result.status if result else "NOT_TESTED",
                reason=result.reason if result else "",
                evidence_ids=result.evidence_ids if result else [],
                opened_at=finding.opened_at,
                updated_at=finding.updated_at,
            )
        )
    out.sort(key=lambda f: (f.status == FindingStatus.RESOLVED, SEVERITY_ORDER.index(f.severity)))
    return out
