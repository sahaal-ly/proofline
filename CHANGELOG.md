# Changelog

## Unreleased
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

### Changed
- `.env` needs `PROOFLINE_APP_DB_PASSWORD`; run `scripts/init-env.sh` again to add it.
- `.env` gains `PROOFLINE_SIGNING_KEY`; run `scripts/init-env.sh` again.
