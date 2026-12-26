# Database schema

Conventions: UUID primary keys, `timestamptz` in UTC, `org_id NOT NULL` on every tenant table,
composite foreign keys `(org_id, x_id)` so a row cannot reference another tenant's row.

**Built so far:** identity and organisation tables (migration 0001); integrations, assets,
collection_runs and evidence (0002). Columns for credentials, status and errors on
integrations and runs arrive with Phase 7. The other tables are design only.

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
  organisations ||--o{ audit_entries : records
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
| login_attempts | id, email, ip, at | Sliding window for rate limiting |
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
| audit_entries | org_id, seq, prev_hash, event_type, actor, payload (jsonb), payload_sha256, occurred_at, entry_hash | PK (org_id, seq); insert only |
| audit_chain_heads | org_id PK, seq, head_hash | Row lock serialises appends |
| checkpoints | org_id, seq, key_id, head_hash, signed_at, public_key, signature | PK (org_id, seq, key_id); insert only |
| reports | id, org_id, created_by, created_at, content_sha256, body | |
| jobs | id, org_id, kind, payload, run_after, attempts, locked_at, status | |

Finding status: `open -> acknowledged -> resolved`, or `risk_accepted` (needs reason and expiry).
A finding auto-resolves only on a fresh PASS, never because collection failed.

## Database roles
- `proofline` (bootstrap owner): runs `python -m app.bootstrap` (migrations) only.
- `proofline_runtime`: group role holding the table privileges; cannot log in.
- `proofline_app`: the login role of the API, a member of the group. No SUPERUSER or
  BYPASSRLS, and not a table owner.
- Later tables `evidence`, `evaluations` and `audit_entries` get no UPDATE or DELETE grant.

**As built in Phase 6:** controls live in code (`app/controls/catalog.py`), so there are no
`controls`, `control_settings` or `evaluation_evidence` tables. `evaluations` holds org_id,
asset_id, run_id, control_id, rule_version, status, reason, evidence_ids (jsonb),
evidence_collected_at and evaluated_at. It is insert only.

## Row-level security
Each transaction sets `app.user_id` after authentication and `app.org_id` after the
membership check. With neither set, tenant tables return no rows. With only `app.user_id`, a
user sees their own memberships and organisations. `users`, `sessions` and `login_attempts`
are global and protected by the application.

The policies catch a forgotten filter. They do not stop an attacker who can run arbitrary SQL
as `proofline_app`, because that role can set the context itself.
