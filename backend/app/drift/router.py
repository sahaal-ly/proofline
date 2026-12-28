from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.drift import service
from app.drift.schemas import DriftOut
from app.identity.dependencies import Db
from app.integrations import service as integrations
from app.organisations.dependencies import Access, require_role
from app.organisations.schemas import Role

router = APIRouter(prefix="/organisations/{org_id}/drift", tags=["drift"])

AnyMember = Annotated[Access, Depends(require_role(*Role))]


@router.get("")
def list_drift(
    access: AnyMember, db: Db, limit: Annotated[int, Query(ge=1, le=200)] = 100
) -> list[DriftOut]:
    names = {a.id: a.name for a in integrations.repositories(db, access.org_id)}
    return service.listing(db, access.org_id, names, limit)
