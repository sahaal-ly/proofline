"""Drift events (insert only) and findings (status changes are recorded on the chain)."""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

UPGRADE = """
CREATE TABLE drift_events (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL,
    asset_id uuid NOT NULL,
    evidence_type text NOT NULL,
    field text NOT NULL,
    before jsonb,
    after jsonb,
    before_evidence_id uuid NOT NULL,
    after_evidence_id uuid NOT NULL,
    detected_at timestamptz NOT NULL,
    FOREIGN KEY (org_id, asset_id) REFERENCES assets (org_id, id) ON DELETE CASCADE
);
CREATE INDEX ON drift_events (org_id, detected_at DESC);

CREATE TABLE findings (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL,
    asset_id uuid NOT NULL,
    control_id text NOT NULL,
    status text NOT NULL CHECK (status IN ('open', 'in_progress', 'accepted', 'resolved')),
    note text NOT NULL,
    opened_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,
    FOREIGN KEY (org_id, asset_id) REFERENCES assets (org_id, id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX findings_one_active ON findings (org_id, asset_id, control_id)
    WHERE status <> 'resolved';

GRANT SELECT, INSERT ON drift_events TO proofline_runtime;
GRANT SELECT, INSERT, UPDATE ON findings TO proofline_runtime;
"""


def upgrade() -> None:
    op.execute(UPGRADE)
    for table in ("drift_events", "findings"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {table}_tenant ON {table} "
            "USING (org_id = app_org_id()) WITH CHECK (org_id = app_org_id())"
        )


def downgrade() -> None:
    op.execute("DROP TABLE drift_events, findings")
