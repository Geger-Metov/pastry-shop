# Pastry shop

[![CI](https://github.com/Geger-Metov/pastry-shop/actions/workflows/ci.yml/badge.svg)](https://github.com/Geger-Metov/pastry-shop/actions/workflows/ci.yml)

A full-stack website for a small pastry shop: a multilingual catalog and a custom-order
form. It is an **educational project**: I build it step by step to practice clean backend
architecture, a typed API, a modern Next.js frontend, tests and CI.

<!-- Add screenshots to docs/img/ and show them here, for example:
![Catalog](docs/img/catalog.png) -->

## Features

- Catalog of categories and products with variants (sizes), prices and allergens.
- Three languages: Russian, English, French (the API falls back to Russian when a
  translation is missing).
- Custom-order form: a Server Action sends it to the API, server validation errors are shown
  under the right fields in the user's language, and the typed input is kept after an error.
- Typed API client generated from the backend's OpenAPI schema (no hand-written types).
- Shop settings (currency) come from one place, the backend: `GET /shop`.

## Tech stack

| Part      | Technologies                                                                                   |
| --------- | ---------------------------------------------------------------------------------------------- |
| Backend   | Python, FastAPI, SQLAlchemy 2 (async), Alembic, PostgreSQL, pydantic-settings                  |
| Frontend  | Next.js (App Router, Server Components and Server Actions), next-intl, Tailwind CSS, shadcn/ui |
| API types | openapi-typescript, openapi-fetch                                                              |
| Tests     | pytest (unit and real-database integration tests), coverage, Playwright (end to end)           |
| Tooling   | uv, pnpm, ruff, mypy (strict), ESLint, pre-commit                                              |
| Delivery  | Docker Compose, GitHub Actions                                                                 |

## Quick start (Docker Compose)

Requirements: Docker with Compose.

```bash
cp .env.example .env
# edit .env: set POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD, SHOP_CURRENCY and JWT_SECRET
# (generate the secret with: openssl rand -base64 48)

docker compose up --build
docker compose run --rm backend python -m app.scripts.seed   # demo categories and products
```

- Shop: <http://localhost:3000>
- API documentation: <http://localhost:8000/docs>

The `migrate` service applies the database migrations before the backend starts.

## Development without Docker

Run PostgreSQL yourself (or only `docker compose up db`), then:

```bash
# backend (needs uv)
cd backend
# put DATABASE_URL, SHOP_CURRENCY and RABBITMQ_URL (amqp://USER:PASSWORD@localhost:5672/)
# into backend/.env.local; start the broker with: docker compose up broker
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:create_app --factory --reload
# in another terminal: the relay publishes the outbox events to RabbitMQ
uv run python -m app.outbox.relay

# frontend (needs Node and pnpm), in another terminal
cd frontend
cp .env.example .env.local        # API_URL=http://localhost:8000
pnpm install
pnpm dev
```

After you change the backend API, regenerate the frontend types with the backend running:
`pnpm gen:api`.

## Tests and checks

```bash
# backend: unit tests only
cd backend && uv run pytest tests --ignore=tests/integration

# backend: everything, with coverage (needs a test database whose name ends with _test;
# TEST_RABBITMQ_URL is optional: without it the broker tests are skipped)
TEST_DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@localhost:5432/pastry_test \
TEST_RABBITMQ_URL=amqp://USER:PASSWORD@localhost:5672/ \
  uv run pytest --cov --cov-report=term-missing

# backend: lint and types
uv run ruff check . && uv run ruff format --check . && uv run mypy src tests

# frontend: types, lint, build
cd frontend && pnpm typecheck && pnpm lint && pnpm build

# end to end (the whole stack must be running, see Quick start)
cd frontend && pnpm exec playwright install firefox && pnpm e2e
```

More details are in [`backend/README.md`](backend/README.md). Optional: `pre-commit install`
runs ruff, mypy, prettier and basic file checks before every commit.

## Continuous integration

GitHub Actions (`.github/workflows/ci.yml`) runs on every push to `main` and on pull
requests:

- **backend** on Python 3.12 and 3.15: ruff, mypy, migrations apply cleanly, models match
  migrations (`alembic check`), tests with coverage against a real PostgreSQL.
- **frontend** on Node 24 and 26: typecheck, lint, build.
- **api-types:** regenerates the frontend API types from the backend and fails if the committed
  file is out of date.
- **e2e:** starts the whole stack with Docker Compose and runs the Playwright tests.

## Project structure

```
backend/    FastAPI application
  src/app/
    domain/          business rules and Protocols (no framework code)
    use_cases/       application logic, for example CreateLead
    infrastructure/  database models, repositories, unit of work
    api/             routers, schemas, dependencies, error handlers
frontend/   Next.js application (pages, components, messages in ru / en / fr, e2e tests)
docs/       database design (docs/db) and the admin panel plan (docs/admin-panel)
compose.yaml, .env.example, .github/workflows/ci.yml
```

The database design, with an entity diagram, is in [`docs/db/`](docs/db/README.md).

## Roadmap

- [ ] Notifications about new leads (Telegram and e-mail).
- [ ] Spam protection for the lead form (honeypot, rate limit, consent).
- [ ] Staff login and an admin panel (Vite + React) for managing leads:
      see [`docs/admin-panel/`](docs/admin-panel/README.md).
- [ ] Orders and payments.

## Status

Work in progress. Not production-ready: it is a learning project.
