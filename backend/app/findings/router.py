import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.controls.schemas import AssetRef
from app.findings import service
from app.findings.schemas import FindingOut, FindingUpdate
from app.identity.dependencies import Db
from app.integrations import service as integrations
from app.organisations.dependencies import Access, require_role
from app.organisations.schemas import Role

router = APIRouter(prefix="/organisations/{org_id}/findings", tags=["findings"])

AnyMember = Annotated[Access, Depends(require_role(*Role))]
Editor = Annotated[Access, Depends(require_role(Role.OWNER, Role.ANALYST))]


def assets_of(db: Db, org_id: uuid.UUID) -> list[AssetRef]:
    return [AssetRef(id=a.id, name=a.name) for a in integrations.repositories(db, org_id)]


@router.get("")
def list_findings(access: AnyMember, db: Db) -> list[FindingOut]:
    return service.listing(db, access.org_id, assets_of(db, access.org_id))


@router.patch("/{finding_id}", status_code=204)
def update(finding_id: uuid.UUID, body: FindingUpdate, access: Editor, db: Db) -> None:
    try:
        service.set_status(
            db, access.org_id, access.principal.user.id, finding_id, body.status, body.note
        )
    except service.Unknown:
        raise HTTPException(404, "not found") from None
    except service.NotAllowed as error:
        raise HTTPException(409, str(error)) from None
