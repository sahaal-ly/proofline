"""Users, sessions, organisations, memberships and row-level security."""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

UPGRADE = """
CREATE TABLE users (
    id uuid PRIMARY KEY,
    email text NOT NULL UNIQUE CHECK (email = lower(email)),
    password_hash text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    disabled_at timestamptz
);
CREATE TABLE sessions (
    id uuid PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    token_hash text NOT NULL UNIQUE,
    csrf_hash text NOT NULL,
    expires_at timestamptz NOT NULL,
    last_seen_at timestamptz NOT NULL,
    revoked_at timestamptz
);
CREATE TABLE login_attempts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text NOT NULL,
    ip text NOT NULL,
    at timestamptz NOT NULL
);
CREATE INDEX ON login_attempts (email, at);
CREATE INDEX ON login_attempts (ip, at);
CREATE TABLE organisations (
    id uuid PRIMARY KEY,
    name text NOT NULL,
    slug text NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE memberships (
    org_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('owner', 'analyst', 'viewer')),
    PRIMARY KEY (org_id, user_id)
);
CREATE INDEX ON memberships (user_id);

-- Unset or empty context gives NULL, which matches no row.
CREATE FUNCTION app_org_id() RETURNS uuid LANGUAGE sql STABLE
    AS $$ SELECT nullif(current_setting('app.org_id', true), '')::uuid $$;
CREATE FUNCTION app_user_id() RETURNS uuid LANGUAGE sql STABLE
    AS $$ SELECT nullif(current_setting('app.user_id', true), '')::uuid $$;

ALTER TABLE organisations ENABLE ROW LEVEL SECURITY;
ALTER TABLE organisations FORCE ROW LEVEL SECURITY;
ALTER TABLE memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE memberships FORCE ROW LEVEL SECURITY;

CREATE POLICY organisations_select ON organisations FOR SELECT USING (
    id = app_org_id()
    OR id IN (SELECT org_id FROM memberships WHERE user_id = app_user_id())
);
CREATE POLICY organisations_insert ON organisations FOR INSERT WITH CHECK (id = app_org_id());

CREATE POLICY memberships_select ON memberships FOR SELECT
    USING (org_id = app_org_id() OR user_id = app_user_id());
CREATE POLICY memberships_insert ON memberships FOR INSERT WITH CHECK (org_id = app_org_id());
CREATE POLICY memberships_update ON memberships FOR UPDATE
    USING (org_id = app_org_id()) WITH CHECK (org_id = app_org_id());
CREATE POLICY memberships_delete ON memberships FOR DELETE USING (org_id = app_org_id());

-- Privileges go to a group role; login roles are created by app.bootstrap.
DO $$ BEGIN
    CREATE ROLE proofline_runtime NOLOGIN;
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
GRANT USAGE ON SCHEMA public TO proofline_runtime;
GRANT SELECT, INSERT ON users, organisations TO proofline_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON sessions, memberships TO proofline_runtime;
GRANT SELECT, INSERT, DELETE ON login_attempts TO proofline_runtime;
"""

DOWNGRADE = """
DROP TABLE memberships, organisations, login_attempts, sessions, users;
DROP FUNCTION app_org_id(), app_user_id();
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute(DOWNGRADE)
