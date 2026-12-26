"""A throwaway database, migrated by the real bootstrap and used through the application role."""

import os
from collections.abc import Callable, Iterator

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import make_url

from app.bootstrap import BootstrapSettings, bootstrap
from app.main import create_app
from tests.conftest import reset_caches

TEST_DB = "proofline_test"
TEST_ROLE = "proofline_app_test"
TEST_ROLE_PASSWORD = "fixture-app-role-password"
PASSWORD = "fixture-password-123"  # fixture account password


def _libpq(url: str, **changes: str) -> str:
    changed = make_url(url).set(drivername="postgresql", **changes)
    return changed.render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def urls() -> dict[str, str]:
    admin = os.environ.get("PROOFLINE_TEST_ADMIN_URL")
    if not admin:
        pytest.skip("PROOFLINE_TEST_ADMIN_URL is not set")
    with psycopg.connect(_libpq(admin), autocommit=True) as connection:
        connection.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        connection.execute(f"CREATE DATABASE {TEST_DB}")
    owner = make_url(admin).set(database=TEST_DB)
    app_url = owner.set(username=TEST_ROLE, password=TEST_ROLE_PASSWORD)
    result = {
        "owner": owner.render_as_string(hide_password=False),
        "app": app_url.render_as_string(hide_password=False),
    }
    bootstrap(
        BootstrapSettings(
            migration_database_url=result["owner"],
            app_db_user=TEST_ROLE,
            app_db_password=TEST_ROLE_PASSWORD,
        )
    )
    return result


@pytest.fixture(autouse=True)
def database(urls: dict[str, str], monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    with psycopg.connect(_libpq(urls["owner"])) as connection:
        connection.execute("TRUNCATE users, organisations, login_attempts CASCADE")
    monkeypatch.setenv("PROOFLINE_DATABASE_URL", urls["app"])
    reset_caches()
    yield


@pytest.fixture
def owner_db(urls: dict[str, str]) -> Iterator[psycopg.Connection]:
    with psycopg.connect(_libpq(urls["owner"]), autocommit=True) as connection:
        yield connection


@pytest.fixture
def app_db(urls: dict[str, str]) -> Iterator[psycopg.Connection]:
    with psycopg.connect(_libpq(urls["app"]), autocommit=True) as connection:
        yield connection


class User:
    """A signed-in browser: its own cookie jar plus the CSRF header."""

    def __init__(self, email: str) -> None:
        self.email = email
        self.client = TestClient(create_app(), base_url="https://testserver")
        credentials = {"email": email, "password": PASSWORD}
        registered = self.client.post("/api/auth/register", json=credentials)
        assert registered.status_code == 201, registered.text
        self.id = registered.json()["id"]
        assert self.client.post("/api/auth/login", json=credentials).status_code == 200
        self.client.headers["x-csrf-token"] = self.client.cookies["proofline_csrf"]

    def create_org(self, name: str) -> str:
        response = self.client.post("/api/organisations", json={"name": name})
        assert response.status_code == 201, response.text
        return response.json()["id"]


@pytest.fixture
def sign_up() -> Callable[[str], User]:
    return User
