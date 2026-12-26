# Project status

Last updated: 2026-12-27

## Current phase
Phase 7, token-based GitHub integration and scheduling: **complete** for one public repository.

## Completed
- Phase 1: design (approved).
- Phase 2: public repository, Docker Compose stack, CI.
- Phase 3: accounts, sessions, organisations, roles, row-level security.
- Phase 4: public repository collector, insert-only evidence with hashes, evidence explorer.
- Phase 5: audit chain, verification, signed checkpoints, offline verifier, Integrity screen.
- Phase 6: rules engine, ten controls (five automated), chained results, Controls screen.
- Phase 7: encrypted token, token collector and rules for all ten controls, worker.

## Incomplete
- Phases 8-12: drift,
  findings, dashboard, reports, security review, release.

## Known limitations
- The token checks have run against one public repository only; private repositories and
  rulesets are fixture-tested.
- With a read-only token, ruleset bypass lists are expected to stay hidden (NEEDS_REVIEW).
- "Disabled" and "no permission" are not told apart for Dependabot and code scanning.
- Whether a token can write cannot be detected.
- Encryption and signing keys are in `.env` beside the database; no rotation.
- A crash can leave a run marked `running`. Expired tokens are not warned about in advance.
- No per-organisation control settings. Evidence older than 24 hours reads as stale.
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
- Backend: 162 passed; ruff and mypy clean. Frontend: 18 passed.
- Real run on `sahaal-ly/proofline` with a read-only token: 9 controls PASS. PL-GH-02 FAIL,
  because a solo maintainer cannot approve their own pull request.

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
- `main` requires a pull request and passing CI. No approval is required (see PL-GH-02).
- Product name needs a check before public launch.

## Next milestone
Phase 8: drift detection and findings.
