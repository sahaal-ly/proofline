import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.evidence import service
from app.evidence.schemas import EvidenceDetail, EvidencePage, EvidenceSummary, Outcome
from app.identity.dependencies import Db
from app.organisations.dependencies import Access, require_role
from app.organisations.schemas import Role

router = APIRouter(prefix="/organisations/{org_id}/evidence", tags=["evidence"])
AnyMember = Annotated[Access, Depends(require_role(*Role))]


@router.get("")
def list_evidence(
    access: AnyMember,
    db: Db,
    asset_id: uuid.UUID | None = None,
    evidence_type: Annotated[str | None, Query(max_length=60)] = None,
    outcome: Outcome | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> EvidencePage:
    total, items = service.page(db, access.org_id, asset_id, evidence_type, outcome, limit, offset)
    return EvidencePage(total=total, items=[EvidenceSummary.model_validate(e) for e in items])


@router.get("/{evidence_id}")
def get_evidence(evidence_id: uuid.UUID, access: AnyMember, db: Db) -> EvidenceDetail:
    found = service.get(db, access.org_id, evidence_id)
    if found is None:
        raise HTTPException(404, "not found")
    summary = EvidenceSummary.model_validate(found).model_dump()
    return EvidenceDetail(
        **summary,
        run_id=found.run_id,
        source_uri=found.source_uri,
        collector_version=found.collector_version,
        schema_version=found.schema_version,
        normalised=found.normalised,
        raw_redacted=found.raw_redacted.decode("utf-8", errors="replace"),
        raw_sha256=found.raw_sha256,
        normalised_sha256=found.normalised_sha256,
    )
