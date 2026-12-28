import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app import health
from app.controls.router import router as controls_router
from app.core.config import get_settings
from app.core.http import reject_cross_origin_writes, validation_error
from app.core.security_headers import add_security_headers
from app.drift.router import router as drift_router
from app.evidence.router import router as evidence_router
from app.findings.router import router as findings_router
from app.identity.router import router as auth_router
from app.integrations.router import router as repositories_router
from app.integrations.router import token_router
from app.integrity.router import router as integrity_router
from app.organisations.router import router as organisations_router
from app.reports.router import router as reports_router


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="PROOFLINE API",
        version="0.0.1",
        docs_url="/docs" if settings.enable_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.enable_docs else None,
    )
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    app.middleware("http")(reject_cross_origin_writes)
    app.middleware("http")(add_security_headers)  # added last, so it wraps every response
    app.add_exception_handler(RequestValidationError, validation_error)
    for router in (
        health.router,
        auth_router,
        organisations_router,
        repositories_router,
        evidence_router,
        integrity_router,
        controls_router,
        token_router,
        drift_router,
        findings_router,
        reports_router,
    ):
        app.include_router(router, prefix="/api")
    return app
