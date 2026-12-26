import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.bootstrap import ALEMBIC_INI, BootstrapSettings, bootstrap
from tests.integration.conftest import TEST_ROLE, TEST_ROLE_PASSWORD

pytestmark = pytest.mark.integration


def test_ready_against_real_postgresql(client: TestClient) -> None:
    assert client.get("/api/health/ready").json()["database"] == "reachable"


def test_migrations_reverse_and_bootstrap_repeats(urls: dict[str, str]) -> None:
    config = Config(ALEMBIC_INI)
    config.attributes["url"] = urls["owner"]
    command.downgrade(config, "base")
    settings = BootstrapSettings(
        migration_database_url=urls["owner"],
        app_db_user=TEST_ROLE,
        app_db_password=TEST_ROLE_PASSWORD,
    )
    bootstrap(settings)
    bootstrap(settings)
