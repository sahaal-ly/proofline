"""Control evaluations, insert only."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

UPGRADE = """
CREATE TABLE evaluations (
    id uuid PRIMARY KEY,
    org_id uuid NOT NULL,
    asset_id uuid NOT NULL,
    run_id uuid NOT NULL,
    control_id text NOT NULL,
    rule_version integer NOT NULL,
    status text NOT NULL CHECK (status IN ('PASS', 'FAIL', 'NEEDS_REVIEW', 'NOT_TESTED')),
    reason text NOT NULL,
    evidence_ids jsonb NOT NULL,
    evidence_collected_at timestamptz,
    evaluated_at timestamptz NOT NULL,
    FOREIGN KEY (org_id, asset_id) REFERENCES assets (org_id, id) ON DELETE CASCADE,
    FOREIGN KEY (org_id, run_id) REFERENCES collection_runs (org_id, id) ON DELETE CASCADE
);
CREATE INDEX ON evaluations (org_id, asset_id, control_id, evaluated_at DESC);
GRANT SELECT, INSERT ON evaluations TO proofline_runtime;
ALTER TABLE evaluations ENABLE ROW LEVEL SECURITY;
ALTER TABLE evaluations FORCE ROW LEVEL SECURITY;
CREATE POLICY evaluations_tenant ON evaluations
    USING (org_id = app_org_id()) WITH CHECK (org_id = app_org_id());
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute("DROP TABLE evaluations")
