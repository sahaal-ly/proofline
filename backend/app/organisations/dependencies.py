import uuid
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import HTTPException

from app.core.db import set_context
from app.identity.dependencies import CurrentPrincipal, Db, Principal
from app.organisations import service
from app.organisations.schemas import Role


@dataclass(frozen=True)
class Access:
    org_id: uuid.UUID
    role: Role
    principal: Principal


def require_role(*allowed: Role) -> Callable[..., Access]:
    """Deny by default: every organisation route names the roles it accepts."""

    def check(org_id: uuid.UUID, principal: CurrentPrincipal, db: Db) -> Access:
        role = service.role_of(db, org_id, principal.user.id)
        if role is None:
            # Same answer for "no such organisation" and "not yours".
            raise HTTPException(404, "not found")
        if role not in allowed:
            raise HTTPException(403, "your role does not allow this")
        set_context(db, "app.org_id", org_id)
        return Access(org_id, role, principal)

    return check
