import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.identity import service as identity
from app.identity.dependencies import CurrentPrincipal, Db
from app.organisations import service
from app.organisations.dependencies import Access, require_role
from app.organisations.schemas import (
    MemberAdd,
    MemberOut,
    MemberUpdate,
    OrganisationCreate,
    OrganisationOut,
    Role,
)

router = APIRouter(prefix="/organisations", tags=["organisations"])

AnyMember = Annotated[Access, Depends(require_role(*Role))]
Owner = Annotated[Access, Depends(require_role(Role.OWNER))]


@router.post("", status_code=201)
def create(body: OrganisationCreate, principal: CurrentPrincipal, db: Db) -> OrganisationOut:
    org = service.create(db, body.name, principal.user.id)
    return OrganisationOut(id=org.id, name=org.name, slug=org.slug, role=Role.OWNER)


@router.get("")
def list_mine(principal: CurrentPrincipal, db: Db) -> list[OrganisationOut]:
    return [
        OrganisationOut(id=org.id, name=org.name, slug=org.slug, role=role)
        for org, role in service.list_for_user(db, principal.user.id)
    ]


@router.get("/{org_id}")
def get(access: AnyMember, db: Db) -> OrganisationOut:
    org = service.get(db, access.org_id)
    return OrganisationOut(id=org.id, name=org.name, slug=org.slug, role=access.role)


@router.get("/{org_id}/members")
def list_members(access: AnyMember, db: Db) -> list[MemberOut]:
    members = service.members(db, access.org_id)
    emails = identity.emails_for(db, [m.user_id for m in members])
    out = [MemberOut(user_id=m.user_id, email=emails[m.user_id], role=m.role) for m in members]
    return sorted(out, key=lambda m: m.email)


@router.post("/{org_id}/members", status_code=201)
def add_member(body: MemberAdd, access: Owner, db: Db) -> MemberOut:
    user = identity.find_by_email(db, body.email)
    if user is None:
        raise HTTPException(404, "no account uses that email; ask them to register first")
    try:
        service.add_member(db, access.org_id, access.principal.user.id, user.id, body.role)
    except service.AlreadyMember:
        raise HTTPException(409, "already a member") from None
    return MemberOut(user_id=user.id, email=user.email, role=body.role)


def _change(db: Db, access: Access, user_id: uuid.UUID, role: Role | None) -> None:
    try:
        service.change_member(db, access.org_id, access.principal.user.id, user_id, role)
    except service.NotAMember:
        raise HTTPException(404, "not found") from None
    except service.LastOwner:
        raise HTTPException(409, "an organisation needs at least one owner") from None


@router.patch("/{org_id}/members/{user_id}", status_code=204)
def update_member(user_id: uuid.UUID, body: MemberUpdate, access: Owner, db: Db) -> None:
    _change(db, access, user_id, body.role)


@router.delete("/{org_id}/members/{user_id}", status_code=204)
def remove_member(user_id: uuid.UUID, access: Owner, db: Db) -> None:
    _change(db, access, user_id, None)
