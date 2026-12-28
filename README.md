# PROOFLINE

**Continuous Security Evidence Engine**, a personal project by Sahal K.

[![CI](https://github.com/sahaal-ly/proofline/actions/workflows/ci.yml/badge.svg)](https://github.com/sahaal-ly/proofline/actions/workflows/ci.yml)

PROOFLINE aims to collect technical evidence, evaluate it against security controls with
deterministic rules, and keep a verifiable history.

> **First version of a personal project. Not audited, not for production or formal
> assessments.** It reads GitHub repositories, checks ten controls, records what changes and
> keeps a verifiable history. It has been run with a real token against one repository: this one.

![Dashboard in a local test organisation with two public repositories](docs/screenshots/dashboard.jpg)

![Findings for GitHub's public demo repository, octocat/Hello-World](docs/screenshots/findings.jpg)

![Evidence collected from this repository, shown in a test organisation](docs/screenshots/evidence.jpg)

![Control results for this repository](docs/screenshots/controls.jpg)

![Verification after one record was deliberately edited in a throwaway database](docs/screenshots/integrity.jpg)

## Status
| Works today | Not built or not yet verified |
|---|---|
| Accounts, organisations, roles, row-level security | Change detection tried on a real GitHub setting change (fixture-tested only) |
| Evidence from GitHub with SHA-256 hashes, optional encrypted read-only token | Private repositories and rulesets on real data |
| Hash-chained audit log, verification, signed checkpoints | Independent security review |
| Ten deterministic controls, scheduled collection | TLS, MFA, email verification, password reset |
| Change timeline, findings with severity and remediation | AI analyst |
| Dashboard and HTML report | Integrations other than GitHub |

Details: [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Architecture today
```mermaid
flowchart LR
  B[Browser] -->|127.0.0.1:8080| W[nginx + React]
  W -->|/api| A[FastAPI]
  A --> P[(PostgreSQL)]
  A -->|read-only| G[GitHub API]
  K[worker] --> P
  K -->|read-only| G
```
The target design is in [docs/02-architecture.md](docs/02-architecture.md).

## Install and run
Needs Docker with Compose, and `openssl`.

```bash
git clone https://github.com/sahaal-ly/proofline.git
cd proofline
./scripts/init-env.sh
docker compose up -d --build --wait
```
`init-env.sh` also creates the checkpoint signing key and the token encryption key. After pulling a new version, run it
again: it adds missing values and never changes existing ones.

Open http://127.0.0.1:8080. Stop with `docker compose down`. It is for local use only: there
is no TLS, so session cookies are not marked `Secure` in this stack. Create the first account
on the sign-in screen.

## API
| Method and path | Meaning |
|---|---|
| `GET /api/health/live` | Process is running |
| `GET /api/health/ready` | 200 if the database is reachable, otherwise 503 |
| `POST /api/auth/register`, `/login`, `/logout` · `GET /api/auth/me` | Accounts and sessions |
| `POST`, `GET /api/organisations` · `GET /api/organisations/{org_id}` | Create and read organisations |
| `GET`, `POST /api/organisations/{org_id}/members` | List members; add one (owner) |
| `PATCH`, `DELETE /api/organisations/{org_id}/members/{user_id}` | Change role or remove (owner) |
| `GET`, `POST /api/organisations/{org_id}/repositories` | List or add monitored repositories |
| `DELETE /api/organisations/{org_id}/repositories/{asset_id}` | Stop monitoring (evidence is kept) |
| `POST /api/organisations/{org_id}/repositories/{asset_id}/collect` | Collect now (owner, analyst) |
| `GET /api/organisations/{org_id}/evidence` · `/{evidence_id}` | Browse evidence |
| `GET /api/organisations/{org_id}/integrity` · `/chain` | Chain status, checkpoints; export the chain |
| `POST /api/organisations/{org_id}/integrity/verify` | Verify, optionally against a saved checkpoint |
| `POST /api/organisations/{org_id}/integrity/checkpoints` | Sign the current position (owner, analyst) |
| `GET /api/organisations/{org_id}/controls` | Current control results per repository |
| `GET /api/organisations/{org_id}/findings` · `PATCH .../{finding_id}` | List findings; update status (owner, analyst) |
| `GET /api/organisations/{org_id}/drift` | Changes between collections |
| `GET /api/organisations/{org_id}/integrity/activity` | Latest audit entries |
| `POST /api/organisations/{org_id}/reports` | Build an HTML report (owner, analyst) |
| `GET`, `PUT`, `DELETE /api/organisations/{org_id}/github-token` | Token status; connect or remove (owner) |

Writes by a signed-in user need the `X-CSRF-Token` header with the value of the
`proofline_csrf` cookie. Set `PROOFLINE_ENABLE_DOCS=true` on the API for interactive docs.

## Documentation
- [Requirements and scope](docs/01-product.md)
- [Architecture](docs/02-architecture.md)
- [Database design](docs/03-data-model.md) (identity, organisation, evidence, integrity and evaluation tables built)
- [Controls and GitHub permissions](docs/04-controls-and-github.md)
- [Evidence integrity](docs/05-integrity.md)
- [Threat model](docs/06-threat-model.md)
- [Testing, roadmap, risks](docs/07-testing-roadmap-risks.md)
- [Contributing and testing guide](CONTRIBUTING.md) · [Security policy](SECURITY.md)

## Licence
[Apache 2.0](LICENSE)
