import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.db import get_engine
from app.main import create_app

# Fixture value only. Port 1 is never a database, so unit tests cannot reach a real one.
UNREACHABLE_URL = "postgresql+psycopg://fixture:fixture-password@127.0.0.1:1/fixture"


@pytest.fixture(autouse=True)
def clean_caches(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    if not request.node.get_closest_marker("integration"):
        monkeypatch.setenv("PROOFLINE_DATABASE_URL", UNREACHABLE_URL)
    elif "PROOFLINE_DATABASE_URL" not in os.environ:
        pytest.skip("PROOFLINE_DATABASE_URL is not set")
    get_settings.cache_clear()
    get_engine.cache_clear()
    yield
    get_settings.cache_clear()
    get_engine.cache_clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())
