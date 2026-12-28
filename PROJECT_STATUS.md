# Project status

Last updated: 2026-12-28

## Current phase
Phases 8-11 complete. Phase 12 (tagged release) not started.

## Completed
- Phase 1: design (approved).
- Phase 2: public repository, Docker Compose stack, CI.
- Phase 3: accounts, sessions, organisations, roles, row-level security.
- Phase 4: public repository collector, insert-only evidence with hashes, evidence explorer.
- Phase 5: audit chain, verification, signed checkpoints, offline verifier, Integrity screen.
- Phase 6: rules engine, ten controls (five automated), chained results, Controls screen.
- Phase 7: encrypted token, token collector and rules for all ten controls, worker.

- Phase 8: drift detection and findings.
- Phase 9: dashboard, findings and change screens.
- Phase 10: HTML report (print it to PDF from the browser). A PDF library was dropped because
  it pulled in a dependency with an unfixed advisory.
- Phase 11: rate limits on verification and reports, scans, threat model review (self-review).

## Incomplete
- Phase 12: `v0.1.0` release.
- AI analyst (after MVP).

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
  evidence. It is limited to 10 a minute per organisation, in one process only.
- Findings and reports have no pagination. A change is found only if it is still there at
  the next collection.
- Signing key and database are on the same machine; no key rotation.
- Truncation or a full rewrite is only detected against a checkpoint saved elsewhere.
- Unauthenticated GitHub limit: 60 requests an hour, shared by all organisations.
- Local use only: no TLS, email verification, password reset or MFA.
- Registration and member invitation reveal whether an email has an account.
- Sign-in events go to the application log only, not the audit chain.
- Container base images are pinned by tag, not digest.

## Known bugs
None known.

## Test results (local, 2026-12-28)
- Backend: 179 passed against PostgreSQL; ruff and mypy clean. Frontend: 20 passed.
- `pip-audit`, `npm audit`, `gitleaks`: nothing found. `bandit`: 5 notes, reviewed as false
  positives (label strings, a type assert, a `SafeLoader` subclass, XML escaping only).
- Fresh throwaway stack: two public repositories collected, findings opened, one updated in
  the browser, report generated through the API.

Real change test (2026-12-28, `sahaal-ly/proofline`): allowing Actions to approve pull requests
produced a change record and a PL-GH-09 finding; turning it off again produced a second change
record and resolved the finding.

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
Release `v0.1.0`.
