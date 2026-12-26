# Database schema

Conventions: UUID primary keys, `timestamptz` in UTC, `org_id NOT NULL` on every tenant table,
composite foreign keys `(org_id, x_id)` so a row cannot reference another tenant's row.

## Entity relationship diagram
```mermaid
erDiagram
  organisations ||--o{ memberships : has
  users ||--o{ memberships : holds
  users ||--o{ sessions : opens
  organisations ||--o{ integrations : owns
  integrations ||--o| integration_credentials : secured_by
  integrations ||--o{ assets : discovers
  integrations ||--o{ collection_runs : runs
  collection_runs ||--o{ evidence : produces
  assets ||--o{ evidence : describes
  controls ||--o{ control_settings : configured_by
  organisations ||--o{ control_settings : sets
  controls ||--o{ evaluations : evaluated_as
  assets ||--o{ evaluations : target_of
  evaluations ||--o{ evaluation_evidence : cites
  evidence ||--o{ evaluation_evidence : cited_in
  assets ||--o{ drift_events : changes
  assets ||--o{ findings : affected_by
  controls ||--o{ findings : violated
  findings ||--o{ finding_events : history
  findings ||--o{ finding_evidence : supported_by
  evidence ||--o{ finding_evidence : supports
  organisations ||--o{ audit_events : records
  organisations ||--|| audit_chain_heads : tracks
  organisations ||--o{ checkpoints : anchors
  organisations ||--o{ reports : generates
  organisations ||--o{ jobs : queues
```

## Tables
| Table | Key columns | Notes |
|---|---|---|
| organisations | id, name, slug (unique), created_at | |
| users | id, email (unique, case-insensitive), password_hash, disabled_at | Global, not tenant-scoped |
| memberships | (org_id, user_id) PK, role | `owner`, `analyst`, `viewer` |
| sessions | id, user_id, token_hash (unique), csrf_hash, expires_at, revoked_at | Raw token never stored |
| integrations | id, org_id, kind, display_name, status, last_success_at, last_error | |
| integration_credentials | integration_id, org_id, ciphertext, nonce, key_version, expires_at | AES-256-GCM |
| assets | id, org_id, integration_id, kind, external_id, name, active | Unique (integration_id, external_id) |
| collection_runs | id, org_id, integration_id, started_at, finished_at, status, error | `partial` is a valid status |
| evidence | id, org_id, run_id, asset_id, evidence_type, source_uri, collected_at, collector_version, schema_version, http_status, outcome, raw_redacted (bytea), normalised (jsonb), raw_sha256, normalised_sha256, record_sha256 | Insert only |
| controls | id (e.g. PL-GH-01), title, iso_refs, severity, rule_version, remediation | Global, seeded from code |
| control_settings | (org_id, control_id) PK, enabled, max_evidence_age, params | |
| evaluations | id, org_id, control_id, asset_id, status, last_determinate_status, reason_code, details, rule_version, params, evaluated_at | Insert only; latest is current |
| evaluation_evidence | evaluation_id, evidence_id, org_id | |
| drift_events | id, org_id, asset_id, evidence_type, before_id, after_id, field_path, old_value, new_value, detected_at | |
| findings | id, org_id, control_id, asset_id, severity, status, title, business_impact, opened_at, resolved_at | One open finding per (control, asset) |
| finding_events | id, org_id, finding_id, actor_id, from_status, to_status, note, at | |
| finding_evidence | finding_id, evidence_id, org_id | |
| audit_events | id, org_id, seq, event_type, actor_type, actor_id, payload (jsonb), payload_sha256, prev_hash, entry_hash, occurred_at | Unique (org_id, seq); insert only |
| audit_chain_heads | org_id PK, seq, entry_hash | Row lock serialises appends |
| checkpoints | id, org_id, seq, head_hash, signature, key_id, created_at | |
| reports | id, org_id, created_by, created_at, content_sha256, body | |
| jobs | id, org_id, kind, payload, run_after, attempts, locked_at, status | |

Finding status: `open -> acknowledged -> resolved`, or `risk_accepted` (needs reason and expiry).
A finding auto-resolves only on a fresh PASS, never because collection failed.

## Database roles
- `proofline_owner`: runs Alembic only.
- `proofline_app`: API and worker; not a table owner; no UPDATE or DELETE on `evidence`,
  `evaluations` or `audit_events`; `FORCE ROW LEVEL SECURITY` applies.
- RLS key: `SET LOCAL app.org_id` inside each transaction. Unset means no rows.
- Lookups that happen before a tenant is known (login, job claiming) get narrow, explicit
  policies, designed and tested in Phase 3.
