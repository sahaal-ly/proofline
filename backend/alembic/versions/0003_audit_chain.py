"""Audit chain and checkpoints; existing evidence is added to the chain."""

from alembic import op
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.integrity import service as integrity

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TABLES = ("audit_chain_heads", "audit_entries", "checkpoints")

UPGRADE = """
CREATE TABLE audit_chain_heads (
    org_id uuid PRIMARY KEY REFERENCES organisations ON DELETE CASCADE,
    seq bigint NOT NULL,
    head_hash text NOT NULL
);
CREATE TABLE audit_entries (
    org_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
    seq bigint NOT NULL,
    prev_hash text NOT NULL,
    event_type text NOT NULL,
    actor text,
    payload jsonb NOT NULL,
    payload_sha256 text NOT NULL,
    occurred_at timestamptz NOT NULL,
    entry_hash text NOT NULL,
    PRIMARY KEY (org_id, seq)
);
CREATE TABLE checkpoints (
    org_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
    seq bigint NOT NULL,
    key_id text NOT NULL,
    head_hash text NOT NULL,
    signed_at text NOT NULL,
    public_key text NOT NULL,
    signature text NOT NULL,
    PRIMARY KEY (org_id, seq, key_id)
);

GRANT SELECT, INSERT, UPDATE ON audit_chain_heads TO proofline_runtime;
-- Insert only, like evidence.
GRANT SELECT, INSERT ON audit_entries, checkpoints TO proofline_runtime;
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
    _adopt_existing_evidence()


def _adopt_existing_evidence() -> None:
    """Marked "adopted": the chain vouches for these from now, not from when they were collected."""
    with Session(bind=op.get_bind()) as session:
        rows = session.execute(
            text("SELECT org_id, id, record_sha256 FROM evidence ORDER BY org_id, collected_at, id")
        ).all()
        for org_id, evidence_id, record_sha256 in rows:
            session.execute(
                text("SELECT set_config('app.org_id', :org, true)"), {"org": str(org_id)}
            )
            payload = {"evidence_id": str(evidence_id), "record_sha256": record_sha256}
            integrity.append(session, org_id, "evidence.adopted", None, payload)
        session.flush()


def downgrade() -> None:
    op.execute("DROP TABLE checkpoints, audit_entries, audit_chain_heads")
