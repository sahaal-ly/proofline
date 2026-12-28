from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.controls import service as controls
from app.controls.schemas import AssetRef
from app.core import limits
from app.drift import service as drift
from app.findings import service as findings
from app.identity.dependencies import Db
from app.integrations import service as integrations
from app.integrity import dependencies as verification
from app.integrity import service as integrity
from app.organisations import service as organisations
from app.organisations.dependencies import Access, require_role
from app.organisations.schemas import Role
from app.reports import html

router = APIRouter(prefix="/organisations/{org_id}/reports", tags=["reports"])

Editor = Annotated[Access, Depends(require_role(Role.OWNER, Role.ANALYST))]


@router.post("", response_class=Response)
def create(access: Editor, db: Db) -> Response:
    """Built on request, not stored. Its hash goes on the chain so a copy can be checked."""
    org_id = access.org_id
    limits.check(f"report:{org_id}", limit=5)
    checked = verification.verify_now(db, org_id)
    head = integrity.head(db, org_id)
    repositories = integrations.repositories(db, org_id)
    everything = [AssetRef(id=a.id, name=a.name) for a in repositories]
    active = [AssetRef(id=a.id, name=a.name) for a in repositories if a.active]
    now = datetime.now(UTC)
    document = html.build(
        organisations.get(db, org_id).name,
        now,
        head.head_hash if head else None,
        checked,
        controls.overview(db, org_id, active),
        findings.listing(db, org_id, everything),
        drift.listing(db, org_id, {a.id: a.name for a in everything}, 50),
    )
    db.commit()  # leave the read-only snapshot before writing
    digest = integrity.sha256_hex(document)
    payload = {"sha256": digest, "verified": checked.ok}
    integrity.append(db, org_id, "report.generated", access.principal.user.id, payload)
    db.commit()
    return Response(
        document,
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="proofline-{now:%Y%m%d-%H%M}.html"',
            "X-Report-SHA256": digest,
        },
    )
