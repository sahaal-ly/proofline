"""Integrations, assets, collection runs and insert-only evidence."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABLES = ("integrations", "assets", "collection_runs", "evidence")

UPGRADE = """
CREATE TABLE integrations (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
    kind text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (org_id, kind),
    UNIQUE (org_id, id)
);
CREATE TABLE assets (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL,
    integration_id uuid NOT NULL,
    kind text NOT NULL,
    external_id text NOT NULL,
    name text NOT NULL,
    active boolean NOT NULL DEFAULT true,
    last_attempt_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (integration_id, external_id),
    UNIQUE (org_id, id),
    FOREIGN KEY (org_id, integration_id) REFERENCES integrations (org_id, id) ON DELETE CASCADE
);
CREATE TABLE collection_runs (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL,
    integration_id uuid NOT NULL,
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    status text NOT NULL CHECK (status IN ('running', 'succeeded', 'partial', 'failed')),
    UNIQUE (org_id, id),
    FOREIGN KEY (org_id, integration_id) REFERENCES integrations (org_id, id) ON DELETE CASCADE
);
CREATE TABLE evidence (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL,
    run_id uuid NOT NULL,
    asset_id uuid NOT NULL,
    evidence_type text NOT NULL,
    source_uri text NOT NULL,
    collected_at timestamptz NOT NULL,
    collector_version text NOT NULL,
    schema_version integer NOT NULL,
    http_status integer,
    outcome text NOT NULL CHECK (outcome IN
        ('collected', 'not_found', 'forbidden', 'rate_limited', 'moved', 'error')),
    raw_redacted bytea NOT NULL,
    normalised jsonb NOT NULL,
    raw_sha256 text NOT NULL,
    normalised_sha256 text NOT NULL,
    record_sha256 text NOT NULL,
    FOREIGN KEY (org_id, run_id) REFERENCES collection_runs (org_id, id) ON DELETE CASCADE,
    FOREIGN KEY (org_id, asset_id) REFERENCES assets (org_id, id) ON DELETE CASCADE
);
CREATE INDEX ON evidence (org_id, collected_at DESC, id);
CREATE INDEX ON evidence (org_id, asset_id, evidence_type, collected_at DESC);

GRANT SELECT, INSERT ON integrations TO proofline_runtime;
GRANT SELECT, INSERT, UPDATE ON assets, collection_runs TO proofline_runtime;
-- Insert only: the application cannot rewrite or remove evidence.
GRANT SELECT, INSERT ON evidence TO proofline_runtime;
"""


def upgrade() -> None:
    op.execute(UPGRADE)
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {table}_tenant ON {table} "
            "USING (org_id = app_org_id()) WITH CHECK (org_id = app_org_id())"
        )


def downgrade() -> None:
    op.execute("DROP TABLE evidence, collection_runs, assets, integrations")
