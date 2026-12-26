# Project status

Last updated: 2026-12-26

## Current phase
Phase 3, database, authentication and organisation isolation: **complete**.

## Completed
- Phase 1: design (approved).
- Phase 2: public repository, Docker Compose stack, CI.
- Phase 3: migrations, accounts, sessions, organisations, roles, row-level security, screens.

## Incomplete
- Phases 4-12: evidence, integrity, controls, GitHub integration, drift, findings,
  dashboard, reports, security review, release.

## Known limitations
- Local use only: no TLS, so cookies are not `Secure` in the Compose stack.
- No email verification, password reset, password change or MFA.
- Registration and member invitation reveal whether an email has an account.
- Signing out ends the current session only; there is no "sign out everywhere".
- Security events go to the application log. Tamper-evident audit arrives in Phase 5.
- Expired sessions are refused but not yet deleted.
- Container base images are pinned by tag, not digest.

## Known bugs
None known. Fixed during this phase: the screen did not return to sign-in after sign-out.

## Test results (local, 2026-12-26)
- Backend: 42 passed, including isolation tests against real PostgreSQL; ruff and mypy clean.
- Frontend: 10 passed; type check and build succeeded.
- `pip-audit` and `npm audit`: no known vulnerabilities.
- Browser: register, create organisation, last-owner protection, sign out, sign in.

## Decisions
- GitHub-only MVP, modular monolith, cookie sessions, fine-grained token first.
- The API uses a database role that row-level security applies to.
- Members are added by email of an existing account; no email invitations yet.

## Open items
- GitHub permissions in `docs/04` are unverified.
- Product name needs a check before public launch.

## Next milestone
Phase 4: evidence collection and storage.
