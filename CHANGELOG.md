# Changelog

## 0.1.0 - 2026-12-28
### Added
- Phase 1 design documents.
- FastAPI service with liveness and readiness checks and security headers.
- React status page.
- Docker Compose stack (web, API, PostgreSQL), bound to localhost.
- Backend and frontend tests, CI, dependency and secret scanning, Dependabot.
- README, licence, security policy and contributing guide.
- Database migrations, and a separate least-privilege database role for the API.
- Accounts with Argon2id passwords, server-side sessions, CSRF protection and login rate limit.
- Organisations, member roles and tenant isolation with PostgreSQL row-level security.
- Sign-in, onboarding, overview and members screens.
- Collector for public GitHub repositories (no token), with redaction and failure classification.
- Insert-only evidence storage with SHA-256 hashes.
- Repositories and evidence explorer screens.
- Per-organisation hash-chained audit log; existing evidence is added to it on upgrade.
- Verification of evidence, chain and checkpoints; Ed25519-signed checkpoints.
- Chain export and an offline checkpoint verifier.
- Integrity screen.
- Rules engine and ten controls; five evaluated from public data, five reported as NOT_TESTED.
- Workflow file collection (`github-public/2`) for the pinned-Actions control.
- Control results are insert only, chained and covered by verification.
- Controls screen.
- Optional fine-grained GitHub token per organisation, encrypted with AES-256-GCM.
- Token-only collection (`github-token/1`) so all ten controls have rules.
- Scheduled collection by a new `worker` service (every 12 hours by default).
- Integrations screen.
- Change detection between collections, chained and covered by verification.
- Findings with severity, business impact, remediation and status; resolved only by evidence.
- Dashboard, Findings and Changes screens; HTML report with its hash recorded on the chain.
- Rate limits on verification and report generation.

### Changed
- When a repository cannot be read, controls now say so instead of asking for a token.
- `.env` gains `PROOFLINE_ENCRYPTION_KEY`; run `scripts/init-env.sh` again.
- Monitored repositories are now collected automatically.
- `.env` needs `PROOFLINE_APP_DB_PASSWORD`; run `scripts/init-env.sh` again to add it.
- `.env` gains `PROOFLINE_SIGNING_KEY`; run `scripts/init-env.sh` again.
