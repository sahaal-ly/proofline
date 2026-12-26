# Project status

Last updated: 2026-12-26

## Current phase
Phase 2, repository and development environment. CI result on GitHub: pending.

## Completed
- Phase 1 design (approved).
- Backend health service, frontend status page, Docker Compose stack.

## Incomplete
- Phases 3-12: authentication, organisations, evidence, integrity, controls, GitHub
  integration, drift, findings, dashboard, reports, security review, release.

## Known limitations
- No authentication or TLS; local use only.
- No database schema or migrations yet (Phase 3).
- The API connects as the database owner; separate roles arrive in Phase 3.
- Container base images are pinned by tag, not digest.
- Starlette warns that its `httpx` test client support is deprecated.

## Test results (local, 2026-12-26)
- Backend: 8 passed including 1 against real PostgreSQL; ruff and mypy clean.
- Frontend: 4 passed; type check and build succeeded.
- `pip-audit` and `npm audit`: no known vulnerabilities.
- Stack: readiness returned 200, then 503 with the database stopped.

## Decisions
- Phase 1 design approved: GitHub-only MVP, modular monolith, cookie sessions, row-level
  security, fine-grained token first, UI built with each backend phase.

## Open items
- GitHub permissions in `docs/04` are unverified.
- Product name needs a check before public launch.

## Next milestone
Phase 3: database, authentication and organisation isolation.
