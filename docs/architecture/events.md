# Events

The contract between the core and the services. Change it carefully: other services depend on it.

## Transport

- Broker: RabbitMQ.
- One **topic exchange** named `shop.events`. The routing key is the event `type`
  (for example `lead.created`).
- Each consumer has its **own queue**, named `<service>.<event>` (for example
  `notifier.lead-created`), bound to the routing key it needs.
- Each queue has a **dead-letter queue** named `<queue>.dlq`.
- Messages are JSON, `content_type: application/json`, and persistent.

## Envelope

Every event has the same outer shape:

```json
{
  "id": "0f6c9a52-4bde-4a7e-9c1f-3b1f3f2a9d10",
  "type": "lead.created",
  "version": 1,
  "occurred_at": "2026-12-09T14:21:05Z",
  "correlation_id": "b5d3c1e0-6f0a-4a43-8d42-2f1a2d6b9a77",
  "data": {}
}
```

| Field            | Meaning                                                               |
| ---------------- | --------------------------------------------------------------------- |
| `id`             | A UUID created once per event. Consumers use it to skip duplicates.   |
| `type`           | What happened, in the past tense: `<entity>.<fact>`.                  |
| `version`        | The version of the `data` shape for this `type`, starting at 1.       |
| `occurred_at`    | When it happened (UTC, ISO 8601, ends with `Z`).                      |
| `correlation_id` | Copied from the HTTP request that caused the event; used in the logs. |
| `data`           | The payload, described per event below.                               |

## Delivery details

How the relay (`app/outbox/rabbitmq.py`) sends an event. These points were checked against a
real RabbitMQ (`tests/integration/test_rabbitmq.py`).

- The AMQP `message_id` is the event `id`, and the routing key is the event `type`.
- **The `correlation_id` in the body is the one to use.** The AMQP property of the same name
  is filled with a generated value when the event has no correlation id, so do not read it.
- Messages are published with `mandatory` and publisher confirms. If **no queue** matches the
  routing key, RabbitMQ returns the message instead of storing it, and `publish()` does _not_
  raise: it returns a `Basic.Return` (reason `NO_ROUTE`). The relay turns this into a
  `PublishError`, so the outbox row stays unsent and is tried again.
- A message that a consumer rejects without requeue goes to `<queue>.dlq`. The main queue
  sends it through the default exchange (`x-dead-letter-exchange` is empty,
  `x-dead-letter-routing-key` is the name of the dead-letter queue). The move is asynchronous:
  it can take a moment.
- The relay declares the exchange and the queues at startup (they are created if missing and
  left alone if they exist with the same settings). Changing a setting of an existing queue
  needs the queue to be deleted first, because RabbitMQ refuses to redeclare it.

How the consumer (`notifier`, `notifier/src/notifier/app.py`) receives it. Checked against a
real RabbitMQ (`notifier/tests/integration/test_consumer.py`).

- The notifier declares the **same** exchange and queue as the relay, with the same settings.
  The constants in the two `topology.py` files must stay identical; if they differ, RabbitMQ
  answers `PRECONDITION_FAILED`. The dead-letter queue is declared by the notifier after
  startup (the subscriber declares only the main queue).
- Ack policy `REJECT_ON_ERROR`: a message is acknowledged when the handler returns. When the
  handler raises (unknown version, broken JSON, a failing sender), the message is rejected
  _without_ requeue and goes to `notifier.lead-created.dlq` with its original body. Requeue
  would make an endless hot loop; acknowledging errors would lose the message silently.
- The body is validated by the notifier itself (`EventEnvelope.model_validate_json`), not by
  FastStream, so that error logs never contain the personal data from the event.
- A bad message does not stop the next good ones.
- Idempotency (the broker may deliver an event twice). The notifier keeps one row
  (`event_id`, `channel`) in its own table `sent_notification` for every successful send. A
  channel is called only when it has no row for the event, and its row is written right after
  its send, before the next channel is tried. So after a partial failure (Telegram worked,
  e-mail did not) a retry sends only the e-mail. The order is "send, then write the row": a
  crash between the two can send one message twice, but never loses one. The channel names
  (`telegram`, `email`) are part of the key and must not be renamed.
- When any channel fails, the handler raises `DeliveryFailedError` (event id and channel names,
  no personal data) and the message is rejected as above.

## Event catalog

### `lead.created` (version 1)

Published when a visitor sends the custom-order form and the lead is saved.

| Field                | Type                  | Notes                                       |
| -------------------- | --------------------- | ------------------------------------------- |
| `lead_id`            | integer               | The id in the core database.                |
| `name`               | string                | Needed in the message to the owner.         |
| `phone`              | string                | E.164 format. Needed in the message.        |
| `email`              | string or null        |                                             |
| `desired_date`       | string (date) or null |                                             |
| `servings`           | integer or null       |                                             |
| `budget`             | string or null        | A decimal as a string, like the API prices. |
| `decor`              | string or null        |                                             |
| `comment`            | string or null        |                                             |
| `design_description` | string or null        |                                             |

Consumers: `notifier`.

### Planned

| Event                      | When                                                                                                      | Consumers                |
| -------------------------- | --------------------------------------------------------------------------------------------------------- | ------------------------ |
| `lead.status_changed` (v1) | Staff change a lead status in the admin panel. Data: `lead_id`, `old_status`, `new_status`, `changed_by`. | a future `stats` service |

## Rules for changing events

1. **Adding an optional field is allowed** without changing the version. Consumers must
   **ignore fields they do not know**.
2. **Removing a field, renaming it, or changing its meaning or type is a breaking change.**
   Publish a new `version` (or a new `type`), keep publishing the old one until every consumer
   has moved, and only then remove it.
3. Every event is described in this file **before** the code is written.
4. A **contract test** in the core checks that the published event matches the schema, and a
   test in each consumer checks that it can read the documented example.
5. Never log the `data` of an event, because it can contain personal data.
