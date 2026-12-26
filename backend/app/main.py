from fastapi import FastAPI

from app import health
from app.core.config import get_settings
from app.core.security_headers import add_security_headers


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="PROOFLINE API",
        version="0.0.1",
        docs_url="/docs" if settings.enable_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.enable_docs else None,
    )
    app.middleware("http")(add_security_headers)
    app.include_router(health.router, prefix="/api")
    return app
