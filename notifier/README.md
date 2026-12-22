# Notifier

A separate service of the pastry shop. It reads the `lead.created` events from RabbitMQ
(queue `notifier.lead-created`) and sends the notifications by Telegram and e-mail.

It does **not** import code from the core (package `app`): the only contract between them is
the message format in [`docs/architecture/events.md`](../docs/architecture/events.md).
`tests/test_architecture.py` checks this rule.

> Status: phase 5, step 3. The message models and the senders (Telegram, e-mail) are here. The
> consumer, the database and the Docker setup come in the next steps; see
> [`docs/architecture/plan.md`](../docs/architecture/plan.md).

## Settings

Environment variables (for a local run, put them into `notifier/.env.local`, which is not
committed):

| Variable             | Meaning                                                              |
| -------------------- | -------------------------------------------------------------------- |
| `RABBITMQ_URL`       | `amqp://USER:PASSWORD@localhost:5672/` (required, treated as secret) |
| `TELEGRAM_BOT_TOKEN` | Telegram channel: bot token (secret)                                 |
| `TELEGRAM_CHAT_ID`   | Telegram channel: chat id. Both are needed to enable the channel     |
| `SMTP_USER`          | E-mail channel: login. With `SMTP_PASSWORD` it enables the channel   |
| `SMTP_PASSWORD`      | E-mail channel: password (secret)                                    |
| `SMTP_HOST`          | Default `smtp.gmail.com`                                             |
| `SMTP_PORT`          | Default `587` (STARTTLS); `465` means implicit TLS                   |
| `MAIL_FROM`          | Sender. Default: `SMTP_USER`                                         |
| `MAIL_TO`            | Recipients, separated by commas. Default: `SMTP_USER`                |

The notifier refuses to start when no channel is configured (neither Telegram nor e-mail):
a notifier that sends nothing would acknowledge every message and lose the notifications.

## Development

```bash
uv sync
uv run ruff check .
uv run ruff format --check .
uv run mypy src tests
uv run pytest
```
