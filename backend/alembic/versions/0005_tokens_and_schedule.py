"""Encrypted GitHub tokens, and a narrow way for the worker to find due repositories."""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

UPGRADE = """
CREATE TABLE github_credentials (
    org_id uuid PRIMARY KEY REFERENCES organisations ON DELETE CASCADE,
    nonce bytea NOT NULL,
    ciphertext bytea NOT NULL,
    login text NOT NULL,
    hint text NOT NULL,
    expires_at timestamptz,
    created_by uuid NOT NULL,
    created_at timestamptz NOT NULL
);
GRANT SELECT, INSERT, UPDATE, DELETE ON github_credentials TO proofline_runtime;
ALTER TABLE github_credentials ENABLE ROW LEVEL SECURITY;
ALTER TABLE github_credentials FORCE ROW LEVEL SECURITY;
CREATE POLICY github_credentials_tenant ON github_credentials
    USING (org_id = app_org_id()) WITH CHECK (org_id = app_org_id());

-- Runs as the owner so it can see across tenants. It returns ids only.
CREATE FUNCTION app_due_assets(attempted_before timestamptz)
RETURNS TABLE (org_id uuid, asset_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp
AS $$
    SELECT a.org_id, a.id FROM assets a
    WHERE a.active AND (a.last_attempt_at IS NULL OR a.last_attempt_at < attempted_before)
    ORDER BY a.last_attempt_at NULLS FIRST
    LIMIT 20
$$;
REVOKE ALL ON FUNCTION app_due_assets(timestamptz) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app_due_assets(timestamptz) TO proofline_runtime;
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute("DROP FUNCTION app_due_assets(timestamptz); DROP TABLE github_credentials")
