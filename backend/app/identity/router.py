from fastapi import APIRouter, HTTPException, Request, Response

from app.core.config import get_settings
from app.identity import service
from app.identity.dependencies import CSRF_COOKIE, SESSION_COOKIE, CurrentPrincipal, Db
from app.identity.schemas import Credentials, Registration, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(body: Registration, request: Request, db: Db) -> UserOut:
    if not get_settings().allow_registration:
        raise HTTPException(403, "registration is disabled")
    try:
        user = service.register(db, body.email, body.password.get_secret_value())
    except service.EmailTaken:
        raise HTTPException(409, "that email cannot be registered") from None
    return UserOut(id=user.id, email=user.email)


@router.post("/login")
def login(body: Credentials, request: Request, response: Response, db: Db) -> UserOut:
    ip = request.client.host if request.client else "unknown"
    try:
        new = service.login(db, body.email, body.password.get_secret_value(), ip)
    except service.TooManyAttempts:
        raise HTTPException(429, "too many attempts, try again later") from None
    except service.BadCredentials:
        raise HTTPException(401, "wrong email or password") from None
    settings = get_settings()
    max_age = settings.session_lifetime_minutes * 60
    for name, value, http_only in (
        (SESSION_COOKIE, new.token, True),
        (CSRF_COOKIE, new.csrf_token, False),  # the page reads this to send the header
    ):
        response.set_cookie(
            name,
            value,
            max_age=max_age,
            httponly=http_only,
            secure=settings.cookie_secure,
            samesite="lax",
        )
    return UserOut(id=new.user.id, email=new.user.email)


@router.get("/me")
def me(principal: CurrentPrincipal) -> UserOut:
    return UserOut(id=principal.user.id, email=principal.user.email)


@router.post("/logout", status_code=204)
def logout(principal: CurrentPrincipal, response: Response, db: Db) -> None:
    service.revoke(db, principal.session)
    response.delete_cookie(SESSION_COOKIE)
    response.delete_cookie(CSRF_COOKIE)
