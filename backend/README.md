# Backend

FastAPI + SQLAlchemy 2 (async) + Alembic + PostgreSQL.

## Tests

Unit tests need nothing but dependencies:

```bash
uv run pytest tests --ignore=tests/integration
```

Integration tests (repositories) run against a real PostgreSQL. Create a separate
database whose name ends with `_test` (the tests refuse to run otherwise):

```sql
CREATE DATABASE pastry_test;
```

Then run:

```bash
TEST_DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@localhost:5432/pastry_test uv run pytest
```

The schema is created from the ORM metadata. Every test runs inside a transaction
that is rolled back, so tests do not affect each other. Without `TEST_DATABASE_URL`
the integration tests are skipped.

The tests of the RabbitMQ publisher and of the relay process also need a broker:

```bash
TEST_RABBITMQ_URL=amqp://USER:PASSWORD@localhost:5672/ \
TEST_DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@localhost:5432/pastry_test uv run pytest
```

Without `TEST_RABBITMQ_URL` these tests are skipped. They create and **empty** the real queue
`notifier.lead-created` and its dead-letter queue, so use a broker that holds no real events.

## Run the API

```bash
uv run uvicorn app.main:create_app --factory --reload
```

`create_app()` is a factory, so there is no module-level `app` and importing the module
does not need a `.env.local`. Interactive docs: http://localhost:8000/docs

| Endpoint                                 | Description                                          |
| ---------------------------------------- | ---------------------------------------------------- |
| `GET /categories?locale=ru`              | Active categories                                    |
| `GET /products?locale=ru&category=cakes` | Visible products with variants, images and allergens |
| `GET /products/{slug}?locale=ru`         | One product, 404 if it does not exist or is hidden   |

`locale` is `ru`, `en` or `fr`. A missing or unsupported value means `ru`. Each item has a
`locale` field with the language its text is actually in (a translation may be missing).
Prices are strings (`"1300.50"`) so no precision is lost.
