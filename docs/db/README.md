# Database schema

You can run [`schema.sql`](schema.sql) on an empty database: `psql -f docs/db/schema.sql`.
The real schema lives in the SQLAlchemy models and Alembic migrations. This file is a draft
for review.

```mermaid
erDiagram
    category ||--o{ category : "parent"
    category ||--o{ category_translation : ""
    category ||--o{ product : ""
    category |o--o{ portfolio_item : ""
    product ||--o{ product_translation : ""
    product ||--|{ product_variant : ""
    product ||--o{ product_image : ""
    product ||--o{ product_allergen : ""
    allergen ||--o{ product_allergen : ""
    portfolio_item ||--o{ portfolio_item_translation : ""
    customer ||--o{ orders : ""
    orders ||--|{ order_item : ""
    product_variant ||--o{ order_item : ""
    orders ||--o{ order_status_history : ""
    staff_user |o--o{ order_status_history : "changed_by"
    orders ||--o{ payment : ""
    orders ||--o| delivery : ""
    customer |o--o{ lead : ""
    lead |o--o| orders : "converted_order"
    lead ||--o{ lead_attachment : ""
    customer |o--o{ review : ""
    product |o--o{ review : ""
```

`outbox_event` has no foreign keys on purpose: it is a technical table for events, not part of
the shop model (see [Outbox](#outbox)).

## What changed since the first draft

**Mistakes fixed**

- `order_detail.order_id` / `product_id` were nullable, now `NOT NULL`.
- `timestamp` → `timestamptz` everywhere.
- `code` in the reference tables had no `UNIQUE`; the reference tables themselves were replaced (see below).
- Missing `CHECK` constraints: `quantity > 0`, prices `>= 0`, rating 1–5, the E.164 phone format, and `paid` ⇒ `paid_at` is set.
- Foreign keys had no indexes (Postgres does not create them itself).
- `email varchar(50)` → `varchar(255)`, unique ignoring case (`lower(email)`).
- `price` / `amount`: `numeric(9,2)` → `numeric(10,2)`.

**Decisions**

- **Statuses, payment methods and delivery types are not tables but `varchar + CHECK` plus a
  `StrEnum` in Python.** They are not data but part of the logic (status transitions live in
  code), so JOINs, seed rows and ids in the domain are not needed. Interface names come from
  the frontend translations, by code.
- `order_detail` → `order_item`; `lead_status_id` → `status`.
- `orders.amount` → `total_amount` (items + delivery), calculated in one place: `Order.calculate_total`.
- `delivery.delivery_at` removed: the time for all orders is in `orders.desired_at`.
- `lead.reference_url` replaced by the `lead_attachment` table (several reference pictures).

**Added**

- `orders.desired_at`: the time the order is needed by (the most important field for a pastry shop).
- `orders.public_id` (uuid): for "track my order" links; unlike `id`, it cannot be guessed one by one.
- `product_variant`: cake sizes; **the price now belongs to the variant**, not to the product.
- `*_translation`: names and descriptions of products, categories and portfolio items in `ru` / `en` / `fr`; the `locale` table.
  Allergen and status names are not stored in the database: the frontend translates them by code.
- `product_image`, `slug`, `sort_order`: several photos, readable URLs, manual ordering.
- `allergen` + `product_allergen`, `portfolio_item`, `review` (with moderation).
- `staff_user` (admin panel) and `order_status_history.changed_by` / `comment`.
- `order_item.product_name` / `variant_label` / `comment`: a snapshot of the name and the inscription on the cake.
- `payment.external_id` + a partial unique index: protection against processing a webhook twice.
- `orders.currency`: the order currency (ISO 4217), one per shop, from the settings; item,
  delivery and payment amounts of an order are counted in it. There is no hard-coded currency
  in the schema or the code.
- `lead.desired_date` / `servings` / `budget`.

## Outbox

`outbox_event` is the first technical table. When the application saves a lead, it also writes
a `lead.created` row here **in the same transaction**. A separate relay process reads the rows
with `published_at IS NULL` and sends them to the broker. This way an event is never lost and
never sent for data that was rolled back (see `docs/architecture/`).

| Column            | Meaning                                                                                    |
| ----------------- | ------------------------------------------------------------------------------------------ |
| `id` (uuid)       | One id per event. Created by the application; consumers use it to skip duplicates.         |
| `type`            | What happened, `<entity>.<fact>` in the past tense (`lead.created`). Also the routing key. |
| `version`         | The version of the `payload` shape for this `type`, starting at 1.                         |
| `payload` (jsonb) | The event data. Only JSON types: money and dates are strings.                              |
| `occurred_at`     | When the event happened. Not the same as `published_at`.                                   |
| `correlation_id`  | The id of the HTTP request that caused the event (for logs). `NULL` if there was none.     |
| `published_at`    | `NULL` until the relay has sent the event.                                                 |
| `attempts`        | How many times the relay tried to publish this row.                                        |

- The primary key is a `uuid`, not an identity `bigint`: the id is part of the message and must
  be known before the insert, and it is not guessable.
- The partial index `outbox_event_unpublished_idx` covers only unsent rows, so it stays small
  while the table grows.
- Sent rows are deleted (or archived) later by a cleanup job; this is not decided yet.

## Deliberately NOT included (yet)

- `promotion` / promo codes: after the MVP.
- `ingredient` / `recipe`: that is stock and cost accounting, not a storefront.
- A cart in the database: at the start it is enough to keep it on the client.
- `updated_at` triggers: we set the value from the ORM (`onupdate=func.now()`).
- Working hours, delivery zones and prices, a daily order limit.

## Invariants checked by the application (the database cannot express them)

- An active product has at least one active variant.
- An order with `delivery_type = 'delivery'` has a row in `delivery`; a pickup order does not.
- `orders.total_amount` = the sum of `quantity * price_at_order` + `delivery.cost`.
- A row is written to `order_status_history` when an order is created and on every status change.
- Allowed status transitions: `Order.allowed_next_statuses()`.
- An `outbox_event` row is written in the same transaction as the change it describes, and never
  separately.

## Migrations (Alembic)
