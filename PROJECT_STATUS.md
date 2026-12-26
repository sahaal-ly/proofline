# Project status

Last updated: 2026-12-26

## Current phase
Phase 4, evidence collection and storage: **complete**.

## Completed
- Phase 1: design (approved).
- Phase 2: public repository, Docker Compose stack, CI.
- Phase 3: accounts, sessions, organisations, roles, row-level security.
- Phase 4: public repository collector, insert-only evidence with hashes, evidence explorer.

## Incomplete
- Phases 5-12: integrity verification, controls, token-based GitHub integration, drift,
  findings, dashboard, reports, security review, release.

## Known limitations
- Public repositories only; three kinds of evidence.
- Collection is on demand. Scheduled collection and the worker arrive with Phase 7.
- A collection runs inside the web request; a crash can leave its run marked `running`.
- Hashes are recorded but nothing verifies them yet, and there is no audit chain.
- Unauthenticated GitHub limit: 60 requests an hour, shared by all organisations.
- Local use only: no TLS, email verification, password reset or MFA.
- Registration and member invitation reveal whether an email has an account.
- Security events go to the application log until Phase 5.
- Container base images are pinned by tag, not digest.

## Known bugs
None known.

## Test results (local, 2026-12-26)
- Backend: 83 passed; ruff and mypy clean.
- Frontend: 13 passed; type check and build succeeded.
- `pip-audit`: no known vulnerabilities.
- Browser: collected `sahaal-ly/proofline`; all three records stored; a response hash
  recomputed in the browser matched.

## Decisions
- GitHub-only MVP, modular monolith, cookie sessions, fine-grained token first.
- The API uses a database role that row-level security applies to.
- Public collector built early so screens show real data.
- Hashes are computed at collection, because evidence cannot be edited afterwards.

## Open items
- GitHub token permissions in `docs/04` are unverified.
- The `main` branch of this repository is not protected.
- Product name needs a check before public launch.

## Next milestone
Phase 5: hash verification, audit chain and signed checkpoints.
