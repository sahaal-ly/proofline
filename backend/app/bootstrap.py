"""Prepare the database: apply migrations, then create the application's login role.

Run with owner credentials, once per deployment: python -m app.bootstrap
"""

from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import make_url

ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"


class BootstrapSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PROOFLINE_")

    migration_database_url: SecretStr
    app_db_user: str = "proofline_app"
    app_db_password: SecretStr


def bootstrap(settings: BootstrapSettings) -> None:
    owner_url = settings.migration_database_url.get_secret_value()
    config = Config(ALEMBIC_INI)
    config.attributes["url"] = owner_url
    command.upgrade(config, "head")

    role = sql.Identifier(settings.app_db_user)
    password = sql.Literal(settings.app_db_password.get_secret_value())
    libpq_url = make_url(owner_url).set(drivername="postgresql")
    with psycopg.connect(libpq_url.render_as_string(hide_password=False)) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", (settings.app_db_user,)
        ).fetchone()
        verb = sql.SQL("ALTER" if exists else "CREATE")
        connection.execute(
            sql.SQL(
                "{} ROLE {} LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD {}"
            ).format(verb, role, password)
        )
        connection.execute(sql.SQL("GRANT proofline_runtime TO {}").format(role))


if __name__ == "__main__":
    bootstrap(BootstrapSettings())
    print("database is ready")
