# Plan: events, an outbox, a broker and the notifier service

Do the phases in order. Each ends with something you can run and test. Check a box when the
"done when" line is true. The reasons are in [`README.md`](README.md), the event formats in
[`events.md`](events.md). This plan is independent of the
[admin panel plan](../admin-panel/plan.md), but `lead.status_changed` (phase 9) needs the admin
`PATCH /leads/{id}`.

## Phase 1. A notification port inside the monolith

- [x] A `LeadNotifier` Protocol in `domain/`, with `notify(lead)`.
- [x] Adapters in `infrastructure/`: `TelegramNotifier` and `SmtpNotifier` (settings already
      exist), and a `CompositeNotifier` that calls both.
- [x] `CreateLead` calls the notifier **after the commit**, through FastAPI `BackgroundTasks`.
      A failing notifier must never change the response (log it, do not raise).
- [x] Tests with a fake notifier: it is called once after a successful lead, and not called
      when validation fails or the commit fails. A notifier that raises still gives 201.

Done when: with real Telegram or SMTP settings, a form submission sends a message, and the
tests pass.

## Phase 2. Domain events in one process

- [x] A frozen dataclass `LeadCreated` (`domain/event.py`; see `events.md` for the fields).
- [x] The unit of work collects events raised by use cases (`add_event`); after a successful
      commit it hands them to an in-process event bus (`infrastructure/event_bus.py`).
- [x] The notifier becomes a **subscriber** of `LeadCreated` (`use_cases/notify_lead_created.py`,
      wired in `create_app`); `CreateLead` no longer knows the notifier.
- [x] Tests: the event is raised on success only; a subscriber failure does not affect the lead.

Done when: behavior is the same as phase 1, but `CreateLead` only raises an event.

Implementation notes:

- The slow handler is wrapped with `in_background` (`infrastructure/background.py`), so the HTTP
  response does not wait for SMTP or Telegram. The wrapper keeps a reference to every task and
  logs errors itself, because nobody awaits the task.
- The bus logs only the handler name and the event class, never the event data (it contains a
  name and a phone number).
- Known weakness: a background task that is still running when the server stops is lost. The
  outbox (phase 3) removes this.
- Tests: `test_event_bus.py`, `test_unit_of_work.py`, `test_notify_lead_created.py`,
  `test_background.py`, `test_event_wiring.py` (POST /leads reaches the notifier, no database),
  and the two integration tests in `tests/integration/test_leads_api.py`.

## Phase 3. The outbox

- [x] Table `outbox_event`: `id` (uuid), `type`, `version`, `payload` (jsonb), `occurred_at`,
      `correlation_id`, `published_at` (null until sent), `attempts`. An index on unsent rows.
      Alembic migration, and `alembic check` passes.
- [x] The unit of work **writes events to the outbox in the same transaction** as the lead.
- [x] A relay (`python -m app.outbox.relay`): reads unsent rows with
      `SELECT ... FOR UPDATE SKIP LOCKED`, publishes, marks `published_at`. At first, "publish"
      only logs the event type and id (no payload).
- [x] Tests (real database): a rolled-back lead leaves no outbox row; two relays running at once
      never publish the same row twice; a row stays unsent if publishing fails.
- [x] A `correlation_id` is read from the `X-Request-ID` header (or created) and stored.

Done when: a new lead creates exactly one outbox row, and the relay marks it as published.

Progress notes:

- The relay (`app/outbox/relay.py`) takes a batch of unsent rows with `FOR UPDATE SKIP LOCKED`,
  publishes each one, and marks it in one transaction. Delivery is **at least once**: a crash
  between publishing and committing publishes the row again, so consumers must skip duplicate ids.
- `FOR UPDATE` prevents two relays from taking the same row; `SKIP LOCKED` lets the second
  relay take other rows instead of waiting. Both are tested with a real database.
- The loop sleeps `poll_interval` (1 second) only when a batch was not full, wakes up at once on
  SIGTERM/SIGINT, and survives database errors. A test starts the real process and checks the
  log line and a clean exit.
- `X-Request-ID` is accepted only if it is a valid UUID (otherwise a new one is made), stored in
  the outbox row, and returned in the response header.

- Done and tested (real database): one `POST /leads` writes exactly one row; an invalid lead
  writes none; if the row cannot be written, the lead is not saved either.
- `serialize(event)` (`infrastructure/events/serialization.py`) is a `match` over the event
  types, so mypy reports a missing case when a new event is added. Money and dates become
  strings; a contract test compares the payload fields with `events.md`.
- The in-process notification subscription was removed in phase 5, when the notifier service
  took over: with both, the owner would get two messages. The bus itself stays: the unit of
  work uses it to hand events to the outbox.

## Phase 4. The broker

- [x] Add `rabbitmq` (with the management UI) to `compose.yaml`, with a health check, and the
      credentials in `.env.example`.
- [x] Read the current documentation of FastStream and aio-pika, and record the choice
      (decision 6) in `README.md`.
- [x] Declare the topology on startup: exchange `shop.events`, queue `notifier.lead-created`
      with its dead-letter queue.
- [x] The relay publishes persistent JSON messages with the documented envelope.
- [x] An integration test with a real broker (a CI service container or Testcontainers): a
      published event reaches the queue.

Done when: after a form submission, you see the message in the RabbitMQ management UI.

## Phase 5. The notifier service

- [x] A new folder `notifier/` with its own `pyproject.toml`, `uv.lock`, Dockerfile, tests, and
      README. It must not import code from the core.
- [x] Copy the Telegram and SMTP adapters to it.
- [x] Remove the notification code from the core (done after the whole path worked).
- [x] A consumer for `notifier.lead-created` that parses the envelope and sends the messages.
- [x] Its own settings (tokens and SMTP credentials move out of the core's environment).
- [x] Its own database for processed event ids (decision 7): table `processed_event`, its
      migration and a repository. Using it (skipping duplicates) is phase 6.
- [x] Add it to `compose.yaml` and to CI (lint, mypy, tests).

Done when: with the core, the relay, the broker and the notifier running, a form submission
sends a message, and stopping the notifier first only delays it.

## Phase 6. Reliability

- [x] **Idempotency:** per channel: the table `sent_notification` (`event_id`, `channel`), written
      right after each successful send. Tests: the same event twice gives one message; after a
      partial failure the retry sends only the failed channel.
- [ ] **Retries with backoff** (3 attempts), then the message goes to the dead-letter queue.
      Test with a channel that always fails.
- [ ] **Manual acknowledgement:** ack only after the messages were sent. Test: a crash before
      the ack means redelivery.
- [ ] Graceful shutdown (finish the current message, then stop).
- [ ] A health endpoint or a heartbeat for the consumer, used by `compose.yaml`.
- [ ] A test that kills the relay between "saved" and "published": the event is still delivered
      after it restarts.

Done when: you can stop and start any one component at any time and no lead or message is
lost.

## Phase 7. Observability

- [ ] The correlation id goes through: HTTP request, outbox row, event, consumer logs.
- [ ] Structured (JSON) logs in both services, without personal data.
- [ ] Look at the queue length and the dead-letter queue in the RabbitMQ UI, and write the
      steps to inspect and replay a dead-lettered message in `docs/`.
- [ ] Optional: OpenTelemetry traces across both services.

Done when: from one correlation id you can find every log line for one form submission.

## Phase 8. CI and end-to-end tests

- [ ] CI starts the whole stack with RabbitMQ and the notifier.
- [ ] A fake Telegram (a small HTTP server) and a fake SMTP server (for example MailHog).
- [ ] A Playwright test: submit the form, then check that the fake SMTP server received the
      message.
- [ ] Contract tests for `lead.created`: the core's output matches the schema, and the notifier
      reads the documented example.

Done when: CI is green with the notifier included.

## Phase 9 (optional). A second consumer

- [ ] The admin `PATCH /leads/{id}` raises `lead.status_changed` through the same outbox.
- [ ] A small `stats` service with its own database that builds counts per status from events.
- [ ] A read-only page for it in the admin panel.
- [ ] Review: what did the second consumer cost, compared with the first? Write it down.

## Retrospective (after phase 8)

Answer in writing: What was harder than expected? Which failure surprised me? Would I split
this in a real project, and why or why not? These notes are the most useful result of the
exercise.
