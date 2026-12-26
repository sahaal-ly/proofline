# PROOFLINE

**Continuous Security Evidence Engine**, a personal project by Sahal K.

[![CI](https://github.com/sahaal-ly/proofline/actions/workflows/ci.yml/badge.svg)](https://github.com/sahaal-ly/proofline/actions/workflows/ci.yml)

PROOFLINE aims to collect technical evidence, evaluate it against security controls with
deterministic rules, and keep a verifiable history.

> **Early development. Not usable for assessments and not production-ready.**
> Today it is a skeleton: a web page, an API with health checks and a database.
> No evidence is collected and no controls are evaluated yet.

## Status
| Works today | Planned |
|---|---|
| Liveness and readiness endpoints | Accounts and organisation isolation |
| Status page | Evidence collection and integrity checks |
| Docker Compose stack and CI | GitHub integration, ten controls, drift, findings, reports |

Details: [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Architecture today
```mermaid
flowchart LR
  B[Browser] -->|127.0.0.1:8080| W[nginx + React]
  W -->|/api| A[FastAPI]
  A --> P[(PostgreSQL)]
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
Open http://127.0.0.1:8080. Stop with `docker compose down`. It is for local use only: there
is no TLS or authentication yet.

## API
| Method and path | Meaning |
|---|---|
| `GET /api/health/live` | Process is running |
| `GET /api/health/ready` | 200 if the database is reachable, otherwise 503 |

## Documentation
- [Requirements and scope](docs/01-product.md)
- [Architecture](docs/02-architecture.md)
- [Database design](docs/03-data-model.md) (planned, not built)
- [Controls and GitHub permissions](docs/04-controls-and-github.md)
- [Evidence integrity](docs/05-integrity.md)
- [Threat model](docs/06-threat-model.md)
- [Testing, roadmap, risks](docs/07-testing-roadmap-risks.md)
- [Contributing and testing guide](CONTRIBUTING.md) · [Security policy](SECURITY.md)

## Licence
[Apache 2.0](LICENSE)
