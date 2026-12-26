# Project status

Last updated: 2026-12-27

## Current phase
Phase 5, cryptographic integrity: **complete**.

## Completed
- Phase 1: design (approved).
- Phase 2: public repository, Docker Compose stack, CI.
- Phase 3: accounts, sessions, organisations, roles, row-level security.
- Phase 4: public repository collector, insert-only evidence with hashes, evidence explorer.
- Phase 5: audit chain, verification, signed checkpoints, offline verifier, Integrity screen.

## Incomplete
- Phases 6-12: controls, token-based GitHub integration, drift,
  findings, dashboard, reports, security review, release.

## Known limitations
- Public repositories only; three kinds of evidence.
- Collection is on demand. Scheduled collection and the worker arrive with Phase 7.
- A collection runs inside the web request; a crash can leave its run marked `running`.
- Verification runs on demand inside the web request and reads all of an organisation's
  evidence; it is not rate limited.
- Signing key and database are on the same machine; no key rotation.
- Truncation or a full rewrite is only detected against a checkpoint saved elsewhere.
- Unauthenticated GitHub limit: 60 requests an hour, shared by all organisations.
- Local use only: no TLS, email verification, password reset or MFA.
- Registration and member invitation reveal whether an email has an account.
- Sign-in events go to the application log only, not the audit chain.
- Container base images are pinned by tag, not digest.

## Known bugs
None known.

## Test results (local, 2026-12-27)
- Backend: 110 passed (tampering run against real PostgreSQL); ruff and mypy clean.
- Frontend: 15 passed; type check and build succeeded.
- `pip-audit` and `npm audit`: no known vulnerabilities.
- Browser, throwaway stack: collected, signed, verified cleanly; edited one record with SQL;
  verification reported that record.

## Decisions
- GitHub-only MVP, modular monolith, cookie sessions, fine-grained token first.
- The API uses a database role that row-level security applies to.
- Public collector built early so screens show real data.
- Hashes are computed at collection, because evidence cannot be edited afterwards.
- Nothing is signed unless verification passes.
- A checkpoint's own public key is never trusted; the configured or saved key is.

## Open items
- GitHub token permissions in `docs/04` are unverified.
- The `main` branch of this repository is not protected.
- Product name needs a check before public launch.

## Next milestone
Phase 6: rules engine and the ten GitHub controls.
