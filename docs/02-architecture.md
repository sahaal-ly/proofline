# Technical architecture

## 1. Shape
A modular monolith: one codebase, two processes (API and worker), one database.

```mermaid
flowchart LR
  B[React SPA] -->|HTTPS, session cookie| A[FastAPI API]
  A --> P[(PostgreSQL)]
  W[Worker: same codebase] --> P
  W -->|read-only HTTPS| G[GitHub API]
  A -. signed checkpoint export .-> X[Storage outside the database]
```

Pipeline: collect -> redact -> store and hash -> evaluate -> compare -> findings -> audit event.

## 2. Decisions
| Decision | Why | Trade-off |
|---|---|---|
| PostgreSQL job table (`FOR UPDATE SKIP LOCKED`), no Redis/Celery | One less service on 8 GB | Modest throughput |
| Server-side sessions in `HttpOnly`, `Secure`, `SameSite=Lax` cookie + CSRF token; no JWT | Instant revocation; scripts cannot read it | A DB lookup per request |
| Argon2id password hashing | Current recommended default | Memory cost must be tuned |
| Row-level security plus scoped queries | One forgotten `WHERE` does not leak a tenant | More care in migrations and tests |
| Fine-grained personal access token first | Smallest correct integration | Long-lived, tied to a person; GitHub App later |
| Rules are pure Python functions | Testable without network or database | Users cannot author rules |
| Sync SQLAlchemy 2.0 | Easier to learn and debug | Less concurrency |
| Python 3.13 in containers, managed with `uv` | Reproducible; your host has 3.14 | Confirm wheels in Phase 2 |

## 3. Backend modules
```
backend/app/
  core/          config, db session, security primitives, errors, logging
  identity/      users, sessions, CSRF, login rate limit
  organisations/ orgs, memberships, role checks
  integrations/  credential encryption, connector interface
    github/      client, collectors, redaction
  evidence/      ingestion, normalisation, canonical JSON, storage
  integrity/     hashing, audit chain, checkpoints, verification
  controls/      catalogue, rules/, evaluation service
  drift/         snapshot comparison
  findings/      lifecycle
  reporting/     report assembly and rendering
  jobs/          queue, scheduler, worker entry point
```
Each module has `router.py`, `schemas.py`, `service.py`, `models.py` as needed. Modules call
each other through `service.py`, `dependencies.py` and `schemas.py` only. An import-boundary test enforces this.

## 4. Frontend screens
| Route | Screen | Main content |
|---|---|---|
| `/login` | Login and registration | |
| `/onboarding` | Organisation setup | Create org, connect GitHub, pick repositories |
| `/` | Dashboard | Status counts, open findings, evidence age, integration health, activity |
| `/evidence`, `/evidence/:id` | Evidence explorer | Filterable table; metadata, redacted payload, hashes |
| `/controls`, `/controls/:id` | Controls | Status per asset, reasoning, remediation |
| `/integrations` | Integrations | Connection state, granted access, last run, errors |
| `/findings`, `/findings/:id` | Findings | Severity, status, history, evidence |
| `/drift` | Drift timeline | Before and after values |
| `/integrity` | Verification | Run verification, checkpoints, trust limits |
| `/reports` | Reports | Generate and download |
| `/settings` | Settings | Members, roles, freshness limits |

Stack additions: React Router, TanStack Query. API types are written by hand for now;
generating them from OpenAPI is planned. Every screen
has loading, error and labelled empty states. A control without a working endpoint is not shown.

## 5. Repository layout
```
proofline/
  backend/   app/  alembic/  tests/{unit,integration,security,fixtures}/  pyproject.toml
  frontend/  src/{app,features,components,lib}/  package.json
  docs/      design documents, ADRs, screenshots
  scripts/   local setup scripts
  .github/   workflows/, dependabot.yml
  docker-compose.yml  .env.example  .gitignore
  README.md  LICENSE  SECURITY.md  CONTRIBUTING.md  CHANGELOG.md  PROJECT_STATUS.md
```
