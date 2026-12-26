# Project status

Last updated: 2026-12-27

## Current phase
Phase 6, control evaluation: **complete** for what public data allows.

## Completed
- Phase 1: design (approved).
- Phase 2: public repository, Docker Compose stack, CI.
- Phase 3: accounts, sessions, organisations, roles, row-level security.
- Phase 4: public repository collector, insert-only evidence with hashes, evidence explorer.
- Phase 5: audit chain, verification, signed checkpoints, offline verifier, Integrity screen.
- Phase 6: rules engine, ten controls (five automated), chained results, Controls screen.

## Incomplete
- Phases 7-12: token-based GitHub integration, drift,
  findings, dashboard, reports, security review, release.

## Known limitations
- Public repositories only; four kinds of evidence.
- PL-GH-05 to 09 are always NOT_TESTED; PL-GH-01 to 04 cannot PASS until a token shows
  classic protection and bypass actors.
- No per-organisation control settings. Evidence older than 24 hours reads as stale.
- A repository with no workflow folder shows its collection as `partial`.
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
- Backend: 135 passed; ruff and mypy clean.
- Frontend: 16 passed; type check and build succeeded.
- `pip-audit` and `npm audit`: no known vulnerabilities.
- Browser, throwaway stack, real collection of `sahaal-ly/proofline`: PL-GH-01 to 04 FAIL,
  PL-GH-10 PASS, PL-GH-05 to 09 NOT_TESTED.

## Decisions
- GitHub-only MVP, modular monolith, cookie sessions, fine-grained token first.
- The API uses a database role that row-level security applies to.
- Public collector built early so screens show real data.
- Hashes are computed at collection, because evidence cannot be edited afterwards.
- Nothing is signed unless verification passes.
- A ruleset is not a PASS while bypass actors are unknown.
- Workflow collection added so one control can be judged fully from public data.
- A checkpoint's own public key is never trusted; the configured or saved key is.

## Open items
- GitHub token permissions in `docs/04` are unverified.
- The `main` branch of this repository is not protected.
- Product name needs a check before public launch.

## Next milestone
Phase 7: read-only token GitHub integration and scheduled collection. Needs a fine-grained
token for a test repository, created by the maintainer.
