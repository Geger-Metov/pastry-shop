# Architecture: from a monolith to events and a first microservice

Status: **draft, learning project.** This document records the target architecture and the
decisions behind it. The step-by-step checklist is in [`plan.md`](plan.md), and the event
formats are in [`events.md`](events.md). Related documents: [database](../db/README.md) and
[admin panel](../admin-panel/README.md).

## Goals

- Practice event-driven design, a message broker, and one real microservice, on a project
  where a failure costs nothing.
- Keep the shop working at every step: each phase ends with something that runs and is tested.
- Learn the hard parts on purpose: reliable delivery, duplicates, retries, observability.

## Non-goals

- Splitting the catalog, orders or authentication into services. They share data and rules,
  so splitting them would add network calls and no benefit.
- Kubernetes, service meshes, or several brokers. Docker Compose is enough.
- Performance or scale reasons. The shop does not need microservices; this is for learning.

## Current architecture

One FastAPI application (the "core") with layers: `domain/` (rules and Protocols),
`use_cases/` (for example `CreateLead`), `infrastructure/` (SQLAlchemy repositories, unit of
work) and `api/` (routers and schemas). One PostgreSQL database. The Next.js frontend calls the
API from the server (Server Actions and server components), so the browser never talks to the
backend directly.

## Target architecture

```mermaid
flowchart LR
    Browser([Browser])
    Admin[Admin SPA<br/>Vite + React, static files]
    Web[Next.js frontend]
    Core["Core API (FastAPI)<br/>catalog, leads, staff auth, admin API"]
    DB[(PostgreSQL<br/>core database<br/>+ outbox table)]
    Relay[Outbox relay<br/>same image as core]
    MQ{{RabbitMQ<br/>exchange shop.events}}
    Notifier[Notifier service]
    NDB[(notifier database)]
    TG[Telegram API]
    SMTP[SMTP server]

    Browser --> Web
    Browser --> Admin
    Web -->|HTTP, server side| Core
    Admin -->|HTTP, /api/admin| Core
    Core --> DB
    Relay -->|read unsent rows| DB
    Relay -->|publish| MQ
    MQ -->|lead.created| Notifier
    Notifier --> NDB
    Notifier --> TG
    Notifier --> SMTP
```

Only two things are new compared with today: the **outbox relay** and the **notifier**. The
core stays one application.

### Lead flow

```mermaid
sequenceDiagram
    participant U as Visitor
    participant C as Core API
    participant D as Core database
    participant R as Outbox relay
    participant Q as RabbitMQ
    participant N as Notifier

    U->>C: POST /leads
    C->>D: one transaction: insert lead + insert outbox event
    C-->>U: 201 {id}
    R->>D: select unsent events (FOR UPDATE SKIP LOCKED)
    R->>Q: publish lead.created
    R->>D: mark event as published
    Q->>N: deliver lead.created
    N->>N: skip if event id already processed
    N->>N: send Telegram message and e-mail
    N-->>Q: ack
```

The visitor gets the answer after the first database transaction. Everything after it is
asynchronous, and a failure there never loses the lead.

## Principles

1. **Modular monolith first.** Clear module boundaries inside the core, then extract.
2. **A service owns its data.** No shared tables. A service gets what it needs from events or
   from the API.
3. **Events are facts in the past tense** (`lead.created`), not commands.
4. **At-least-once delivery, idempotent consumers.** A message can arrive twice; handling it
   twice must have the same result as handling it once.
5. **The outbox is the only way to publish.** Never publish to the broker directly from a
   request handler.
6. **Events are a public contract.** They are versioned, documented in
   [`events.md`](events.md), and covered by contract tests.

## Decisions

| #   | Decision                                                                                                                                                                                    | Why                                                                                                                                                                                                                                                              | Alternative we did not choose                                 |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| 1   | The core stays a modular monolith: catalog, leads, staff authentication, admin API (and orders later).                                                                                      | These parts share one database and one set of rules.                                                                                                                                                                                                             | Splitting them into services.                                 |
| 2   | The first extracted service is the **notifier** (Telegram and e-mail for new leads).                                                                                                        | It is naturally asynchronous, a failure must not break the form, and it needs almost no shared data.                                                                                                                                                             | Starting with the admin panel or the catalog.                 |
| 3   | Broker: **RabbitMQ**.                                                                                                                                                                       | Easy to run in Compose, has a management UI, and teaches queues, exchanges, acknowledgements and dead-letter queues.                                                                                                                                             | Redis Streams or NATS (lighter), Kafka (heavier than needed). |
| 4   | Publishing uses the **outbox pattern**: the event is saved in the same transaction as the lead; a relay process publishes it.                                                               | Prevents "saved but not published" and "published but not saved".                                                                                                                                                                                                | Publishing inside the request handler.                        |
| 5   | The relay is a separate process started from the **same image** as the core (`python -m app.outbox.relay`).                                                                                 | No new codebase, and it can be scaled or stopped on its own.                                                                                                                                                                                                     | A thread inside the API process.                              |
| 6   | Python client: **FastStream** (it uses aio-pika underneath).                                                                                                                                | A typed publish/subscribe API that the notifier will reuse; the aio-pika objects are still reachable. One surprise, found by testing on a real broker: for an unroutable message `publish()` does not raise, so our publisher checks the broker's answer itself. | aio-pika alone (a plain library, closer to the protocol).     |
| 7   | The notifier has its **own database** (a separate database on the same PostgreSQL server, with its own user) for processed event ids.                                                       | "A service owns its data", also for the learning value.                                                                                                                                                                                                          | Sharing the core database.                                    |
| 8   | **The admin panel is not a separate microservice.** The admin SPA is a separate deployable (static files), but the admin API stays in the core as its own module (`api/admin/`). See below. | The admin works on the same data as the core and needs immediate consistency.                                                                                                                                                                                    | A separate admin backend (see the analysis below).            |
| 9   | Event envelope: `id`, `type`, `version`, `occurred_at`, `correlation_id`, `data`.                                                                                                           | One format for every event; the `id` enables idempotency, the `correlation_id` enables tracing.                                                                                                                                                                  | Plain payloads without metadata.                              |
| 10  | Events carry **only the data the consumer needs.** Personal data (name, phone) is included only because the notifier must show it.                                                          | Data minimisation: the broker is one more place where personal data can leak.                                                                                                                                                                                    | Sending the whole lead row.                                   |
| 11  | Reliability defaults: manual acknowledgement, 3 retries with backoff, then a dead-letter queue, plus an idempotency table in the consumer.                                                  | Handles crashes, duplicates and poison messages.                                                                                                                                                                                                                 | Automatic acknowledgement.                                    |

### Decision 8: the admin panel and microservices

There are several different things that could be called "a separate admin":

| Option                                                                     | What it is                                                                                                                 | Verdict                                                                                                                                                           |
| -------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A. Admin SPA + admin routes in the core                                    | The SPA is static files; `GET /leads`, `PATCH /leads/{id}` live in the core under their own router module and permissions. | **Chosen.** Simplest, consistent, and the module boundary keeps later options open.                                                                               |
| B. Separate admin backend sharing the core database                        | Two applications reading and writing the same tables.                                                                      | **Rejected.** A distributed monolith: every schema change must be coordinated, with none of the benefits.                                                         |
| C. Separate admin backend calling the core API                             | The admin service is a pass-through proxy.                                                                                 | **Rejected.** Adds a network hop and a second deployment, and no new capability.                                                                                  |
| D. Separate admin service with its own copy of the data, built from events | CQRS style: the admin reads a replica.                                                                                     | **Rejected for now.** The UI would show stale data right after an edit ("I changed the status and the list still shows the old one"), and the staff would notice. |
| E. Same codebase, two entry points                                         | `app.main` (public) and `app.admin_main` (admin) built from one repository and one database, deployed as two containers.   | **Possible later.** It gives a smaller public attack surface and separate scaling, without splitting the data.                                                    |

Two legitimate reasons for separation exist, and neither needs a microservice today:
a smaller public attack surface (use option E, or network rules on `/api/admin`), and
independent scaling (not needed at this size).

**Revisit when:** the admin needs heavy reports that slow the public API (then add a
read-model **stats service** built from events, which is a good second consumer), or a
different team owns the admin, or the admin needs a different technology or release cycle.

## Risks and how we handle them

| Risk                                                                                  | Mitigation                                                                                 |
| ------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| A distributed monolith (services that cannot live without each other or share tables) | Decisions 1, 7; no shared database; review each new service against the principles.        |
| A lost event                                                                          | Outbox plus a relay that retries; a test that kills the relay between save and publish.    |
| A duplicate event                                                                     | Idempotent consumer with a processed-ids table; a test that delivers the same event twice. |
| A poison message that fails forever                                                   | Retry limit, then the dead-letter queue; an alert (at least a log line) on it.             |
| Hard debugging                                                                        | Correlation id in the HTTP request, the event and the logs of every service.               |
| Breaking an event's shape                                                             | Versioned events, additive changes only, contract tests.                                   |
| Personal data in the broker or the logs                                               | Decision 10; do not log event payloads; restrict broker access.                            |
| Too much complexity for the value                                                     | Stop after the notifier. Success is a **working, tested, understood** single extraction.   |

## Definition of success

- A new lead produces a Telegram message and an e-mail even if the notifier was stopped for an
  hour while the lead was created (the messages arrive after it starts).
- Killing the relay or the broker at any moment loses no lead and no notification.
- Delivering the same event twice sends only one message.
- Everything runs with `docker compose up`, and CI tests the whole flow.
