# Contributing

PROOFLINE is in early development. Please open an issue before a large change.

## Tools
Docker, [uv](https://docs.astral.sh/uv/) and Node.js 24 or newer.

## Develop
```bash
./scripts/init-env.sh
docker compose up -d db
set -a; . ./.env; set +a
export PROOFLINE_DATABASE_URL="postgresql+psycopg://proofline:${POSTGRES_PASSWORD}@127.0.0.1:5432/proofline"
(cd backend && uv run uvicorn --factory app.main:create_app --reload)
```
In a second terminal:
```bash
cd frontend && npm ci && npm run dev
```

## Test
```bash
cd backend && uv run ruff check . && uv run mypy app && uv run pytest
cd frontend && npm test && npm run build
```
Integration tests are skipped unless `PROOFLINE_DATABASE_URL` is set.

## Rules
- Never commit secrets or real customer data. Test data is labelled as a fixture.
- Behaviour changes need tests and a CHANGELOG entry.
