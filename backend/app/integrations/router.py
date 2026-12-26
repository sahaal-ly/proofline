import uuid
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException

from app.identity.dependencies import Db
from app.integrations import service
from app.integrations.github.client import get_http_client
from app.integrations.schemas import RepositoryAdd, RepositoryOut, RunOut
from app.organisations.dependencies import Access, require_role
from app.organisations.schemas import Role

router = APIRouter(prefix="/organisations/{org_id}/repositories", tags=["repositories"])

AnyMember = Annotated[Access, Depends(require_role(*Role))]
Editor = Annotated[Access, Depends(require_role(Role.OWNER, Role.ANALYST))]
GitHub = Annotated[httpx.Client, Depends(get_http_client)]


@router.get("")
def list_repositories(access: AnyMember, db: Db) -> list[RepositoryOut]:
    return [RepositoryOut.model_validate(a) for a in service.repositories(db, access.org_id)]


@router.post("", status_code=201)
def add_repository(body: RepositoryAdd, access: Editor, db: Db) -> RepositoryOut:
    try:
        asset = service.add_repository(
            db, access.org_id, access.principal.user.id, body.full_name.strip()
        )
    except service.InvalidName:
        raise HTTPException(422, "use the form owner/repository") from None
    except service.Conflict:
        raise HTTPException(409, "that repository is already monitored") from None
    except service.TooManyRepositories:
        raise HTTPException(409, f"limit of {service.MAX_ACTIVE} repositories reached") from None
    return RepositoryOut.model_validate(asset)


@router.delete("/{asset_id}", status_code=204)
def stop_monitoring(asset_id: uuid.UUID, access: Editor, db: Db) -> None:
    try:
        service.stop_monitoring(db, access.org_id, access.principal.user.id, asset_id)
    except service.UnknownRepository:
        raise HTTPException(404, "not found") from None


@router.post("/{asset_id}/collect", status_code=201)
def collect(asset_id: uuid.UUID, access: Editor, db: Db, github: GitHub) -> RunOut:
    try:
        run, outcomes = service.collect(
            db, github, access.org_id, access.principal.user.id, asset_id
        )
    except service.UnknownRepository:
        raise HTTPException(404, "not found") from None
    except service.CoolingDown:
        raise HTTPException(429, "collected less than a minute ago") from None
    return RunOut(id=run.id, status=run.status, outcomes=outcomes)
