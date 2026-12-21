# Notifier

A separate service of the pastry shop. It reads the `lead.created` events from RabbitMQ
(queue `notifier.lead-created`) and sends the notifications by Telegram and e-mail.

It does **not** import code from the core (package `app`): the only contract between them is
the message format in [`docs/architecture/events.md`](../docs/architecture/events.md).
`tests/test_architecture.py` checks this rule.

> Status: skeleton (phase 5, step 1). The consumer, the senders and the database come in the
> next steps; see [`docs/architecture/plan.md`](../docs/architecture/plan.md).

## Settings

Environment variables (for a local run, put them into `notifier/.env.local`, which is not
committed):

| Variable       | Meaning                                                              |
| -------------- | -------------------------------------------------------------------- |
| `RABBITMQ_URL` | `amqp://USER:PASSWORD@localhost:5672/` (required, treated as secret) |

## Development

```bash
uv sync
uv run ruff check .
uv run ruff format --check .
uv run mypy src tests
uv run pytest
```
