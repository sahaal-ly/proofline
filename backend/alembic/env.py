"""Migrations run as the schema owner, never as the application role."""

import os

from alembic import context
from sqlalchemy import create_engine

url = context.config.attributes.get("url") or os.environ["PROOFLINE_MIGRATION_DATABASE_URL"]

engine = create_engine(url)
with engine.connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
