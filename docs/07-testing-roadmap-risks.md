# Testing, roadmap and risks

## Testing strategy
| Level | Tool | Covers |
|---|---|---|
| Unit | Pytest | Rules (every status branch), canonical JSON, hashing, redaction |
| Integration | Pytest + real PostgreSQL | Migrations, RLS, chain concurrency. Not SQLite |
| Contract | Recorded, sanitised GitHub responses | Collector classification |
| Security | Pytest | Tenant isolation, role matrix, CSRF, canary secrets |
| Frontend | Vitest + Testing Library | States, filters, permissions in UI |
| Live smoke | Manual, a dedicated test repository | Real GitHub behaviour; result recorded |
| CI | GitHub Actions | Lint, types, tests, dependency and secret scans |

Fixtures live in `backend/tests/fixtures/`, are marked as fixtures, and are never loaded by
the application. No coverage target is claimed until measured.

## Roadmap
Estimates assume about 4 hours a day including learning. They are rough, not commitments.

| Phase | Deliverable | Done when | Rough days |
|---|---|---|---|
| 1 | This design | You approve it | - |
| 2 | Repo, Compose, CI, health endpoint | Fresh clone starts; CI green | 2-4 |
| 3 | Schema, auth, RLS, login screen | Isolation tests pass | 7-10 |
| 4 | Evidence pipeline + explorer | Fixture evidence stored and shown | 5-7 |
| 5 | Hashing, chain, checkpoints | Tamper tests pass | 4-6 |
| 6 | Rules engine + controls screen | All status branches tested | 6-9 |
| 7 | GitHub collector | Real repository evaluated; permissions verified | 7-10 |
| 8 | Drift and findings | A real setting change produces both | 5-7 |
| 9 | Dashboard and design polish | All screens use real data | 7-10 |
| 10 | HTML report (AI optional, later) | Report matches stored results | 3-5 |
| 11 | Security testing, docs | Threat model rows tested or listed as open | 5-7 |
| 12 | Release v0.1.0 | Clean-machine install works | 3-4 |

Total: roughly 54-79 working days. Public `v0.0.x` tags can ship after phases 2, 5 and 7.

## Technical risks
| Risk | Impact | Response |
|---|---|---|
| GitHub permissions or plan limits differ from design | Controls stay NOT_TESTED | Spike against a test repo before Phase 4 |
| Rulesets and classic protection interact in subtle ways | False PASS | Fixtures for each combination; NEEDS_REVIEW when unsure |
| RLS misconfiguration | Tenant leak | Tests run as the app role |
| Limited free disk on the development machine | Docker builds fail | Slim images; prune build cache |
| 8 GB RAM | Slow development | Run only the database in Docker while coding |
| Scope creep | No release | Anything outside doc 01 MVP waits for v0.2 |
| Generated code you cannot explain | Weak interviews, hidden bugs | You review and explain each slice; you write some rules and tests |
| Name already used by another software listing | Confusion, trademark exposure | Check before public launch |
| Public repo leaks a secret | Account compromise | Push protection and local secret scan from the first commit |
