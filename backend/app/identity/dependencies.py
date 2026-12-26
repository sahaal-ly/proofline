from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.db import get_db, set_context
from app.core.http import SAFE_METHODS
from app.identity import service
from app.identity.models import User, UserSession

SESSION_COOKIE = "proofline_session"
CSRF_COOKIE = "proofline_csrf"
CSRF_HEADER = "x-csrf-token"

Db = Annotated[Session, Depends(get_db)]


@dataclass(frozen=True)
class Principal:
    user: User
    session: UserSession


def current_principal(request: Request, db: Db) -> Principal:
    """Every route that needs a login depends on this; it also enforces CSRF on writes."""
    token = request.cookies.get(SESSION_COOKIE)
    resolved = service.resolve_session(db, token) if token else None
    if resolved is None:
        raise HTTPException(401, "not signed in")
    user, session = resolved
    if request.method not in SAFE_METHODS:
        if not service.csrf_matches(session, request.headers.get(CSRF_HEADER, "")):
            raise HTTPException(403, "missing or invalid CSRF token")
    set_context(db, "app.user_id", user.id)
    return Principal(user, session)


CurrentPrincipal = Annotated[Principal, Depends(current_principal)]
