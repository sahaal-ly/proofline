from typing import Annotated

from fastapi import APIRouter, Depends

from app.controls import service
from app.controls.schemas import AssetRef, ControlOut
from app.identity.dependencies import Db
from app.integrations import service as integrations
from app.organisations.dependencies import Access, require_role
from app.organisations.schemas import Role

router = APIRouter(prefix="/organisations/{org_id}/controls", tags=["controls"])

AnyMember = Annotated[Access, Depends(require_role(*Role))]


@router.get("")
def list_controls(access: AnyMember, db: Db) -> list[ControlOut]:
    assets = [
        AssetRef(id=a.id, name=a.name)
        for a in integrations.repositories(db, access.org_id)
        if a.active
    ]
    return service.overview(db, access.org_id, assets)
