from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.db import get_engine
from app.main import create_app

# Fixture value only. Port 1 is never a database, so unit tests cannot reach a real one.
UNREACHABLE_URL = "postgresql+psycopg://fixture:fixture-password@127.0.0.1:1/fixture"


def reset_caches() -> None:
    get_settings.cache_clear()
    if get_engine.cache_info().currsize:
        get_engine().dispose()
    get_engine.cache_clear()


@pytest.fixture(autouse=True)
def unit_environment(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("PROOFLINE_DATABASE_URL", UNREACHABLE_URL)
    reset_caches()
    yield
    reset_caches()


@pytest.fixture
def client() -> TestClient:
    # https so that Secure cookies are sent back, as a browser would.
    return TestClient(create_app(), base_url="https://testserver")
