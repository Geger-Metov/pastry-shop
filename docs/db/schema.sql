-- =============================================================================
-- Pastry shop: database schema (PostgreSQL 18)
--
-- Conventions
--   * PK            : bigint GENERATED ALWAYS AS IDENTITY (exception: outbox_event, uuid)
--   * time          : timestamptz (stored in UTC, shown in Asia/Bishkek)
--   * money         : numeric(10, 2); the currency is orders.currency (ISO 4217, a snapshot at
--                     the time of the order), one per shop, taken from the application
--                     settings; the interface language (locale) does not affect it
--   * statuses      : varchar + CHECK, values match the StrEnum classes in backend/src/app/domain
--   * translations  : a separate <entity>_translation table (PK = entity + locale)
--   * FK            : Postgres does NOT create indexes on foreign keys itself - we create them explicitly
--   * index names   : <table>_<column>_idx
--
-- The source of truth for migrations is the SQLAlchemy models + Alembic. This file is a
-- schema draft for review and learning; you can run it in psql on an empty database.
-- =============================================================================


-- =============================================================================
-- Reference data
-- =============================================================================

-- Site locales (ru, en, fr). Must match SUPPORTED_LOCALES in domain/locale.py
CREATE TABLE locale (
    code varchar(5) PRIMARY KEY
);

-- Categories (a tree: "Cakes" -> "Bento cakes")
CREATE TABLE category (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    parent_id  bigint REFERENCES category (id) ON DELETE RESTRICT,
    slug       varchar(100) NOT NULL UNIQUE,   -- for URLs: /catalog/cakes
    sort_order integer      NOT NULL DEFAULT 0,
    is_active  boolean      NOT NULL DEFAULT true,
    CONSTRAINT category_not_own_parent CHECK (parent_id IS NULL OR parent_id <> id)
);
CREATE INDEX category_parent_id_idx ON category (parent_id);

CREATE TABLE category_translation (
    category_id bigint       NOT NULL REFERENCES category (id) ON DELETE CASCADE,
    locale      varchar(5)   NOT NULL REFERENCES locale (code),
    name        varchar(100) NOT NULL,
    description text,
    PRIMARY KEY (category_id, locale)
);

-- Allergens (gluten, nuts, milk, eggs ...). A fixed list: the names are translated on
-- the frontend by code, there is no separate translations table.
CREATE TABLE allergen (
    id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code varchar(50) NOT NULL UNIQUE
);



-- =============================================================================
-- Catalog
-- =============================================================================

CREATE TABLE product (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_id bigint       NOT NULL REFERENCES category (id) ON DELETE RESTRICT,
    slug        varchar(150) NOT NULL UNIQUE,
    sort_order  integer      NOT NULL DEFAULT 0,
    is_active   boolean      NOT NULL DEFAULT true,   -- "deletion" = is_active = false
    created_at  timestamptz  NOT NULL DEFAULT now(),
    updated_at  timestamptz  NOT NULL DEFAULT now()
);
CREATE INDEX product_category_id_idx ON product (category_id);

CREATE TABLE product_translation (
    product_id  bigint       NOT NULL REFERENCES product (id) ON DELETE CASCADE,
    locale      varchar(5)   NOT NULL REFERENCES locale (code),
    name        varchar(150) NOT NULL,
    description text,
    PRIMARY KEY (product_id, locale)
);

-- Product variant (a size or a set). The price lives ONLY here.
-- A simple product = one variant. A cake = several (1 kg, 2 kg ...).
-- The invariant "an active product has at least one variant" is checked by the application.
CREATE TABLE product_variant (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id bigint        NOT NULL REFERENCES product (id) ON DELETE CASCADE,
    weight_g   integer       CHECK (weight_g > 0),   -- grams
    pieces     integer       CHECK (pieces > 0),     -- pieces in a set
    price      numeric(10,2) NOT NULL CHECK (price >= 0),
    sort_order integer       NOT NULL DEFAULT 0,
    is_active  boolean       NOT NULL DEFAULT true,
    -- NULLS NOT DISTINCT (PG15+): two variants (NULL, NULL) also count as a duplicate
    UNIQUE NULLS NOT DISTINCT (product_id, weight_g, pieces)
);
CREATE INDEX product_variant_product_id_idx ON product_variant (product_id);

CREATE TABLE product_image (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id bigint  NOT NULL REFERENCES product (id) ON DELETE CASCADE,
    path       text    NOT NULL,
    sort_order integer NOT NULL DEFAULT 0     -- the first in order = the main photo
);
CREATE INDEX product_image_product_id_idx ON product_image (product_id);

-- Many-to-many link: product <-> allergen
CREATE TABLE product_allergen (
    product_id  bigint NOT NULL REFERENCES product (id)  ON DELETE CASCADE,
    allergen_id bigint NOT NULL REFERENCES allergen (id) ON DELETE RESTRICT,
    PRIMARY KEY (product_id, allergen_id)
);
CREATE INDEX product_allergen_allergen_id_idx ON product_allergen (allergen_id);

-- Portfolio: a gallery of finished work
CREATE TABLE portfolio_item (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_id  bigint REFERENCES category (id) ON DELETE SET NULL,
    image_path   text        NOT NULL,
    sort_order   integer     NOT NULL DEFAULT 0,
    is_published boolean     NOT NULL DEFAULT true,
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX portfolio_item_category_id_idx ON portfolio_item (category_id);

CREATE TABLE portfolio_item_translation (
    portfolio_item_id bigint       NOT NULL REFERENCES portfolio_item (id) ON DELETE CASCADE,
    locale            varchar(5)   NOT NULL REFERENCES locale (code),
    title             varchar(150) NOT NULL,
    description       text,
    PRIMARY KEY (portfolio_item_id, locale)
);


-- =============================================================================
-- People
-- =============================================================================

-- Customer. The phone is in E.164 format (+996555123456, +33612345678); the application normalises it.
CREATE TABLE customer (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name              varchar(100) NOT NULL,
    phone             varchar(16)  NOT NULL UNIQUE
                      CHECK (phone ~ '^\+[1-9][0-9]{7,14}$'),
    email             varchar(255) CHECK (email ~ '^[^@\s]+@[^@\s]+$'),
    preferred_contact varchar(20)
                      CHECK (preferred_contact IN ('phone', 'telegram', 'whatsapp', 'email')),
    locale            varchar(5)   NOT NULL DEFAULT 'ru' REFERENCES locale (code),
    birthday          date,
    notes             text,
    is_active         boolean      NOT NULL DEFAULT true,
    created_at        timestamptz  NOT NULL DEFAULT now(),
    updated_at        timestamptz  NOT NULL DEFAULT now()
);
-- unique email, case-insensitive; NULLs do not conflict with each other
CREATE UNIQUE INDEX customer_email_lower_key ON customer (lower(email));

-- Staff (admin panel login)
CREATE TABLE staff_user (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email         varchar(255) NOT NULL CHECK (email ~ '^[^@\s]+@[^@\s]+$'),
    password_hash text         NOT NULL,           -- argon2/bcrypt, NEVER the password itself
    name          varchar(100) NOT NULL,
    role          varchar(20)  NOT NULL DEFAULT 'admin' CHECK (role IN ('admin', 'baker')),
    is_active     boolean      NOT NULL DEFAULT true,
    created_at    timestamptz  NOT NULL DEFAULT now(),
    last_login_at timestamptz
);
CREATE UNIQUE INDEX staff_user_email_lower_key ON staff_user (lower(email));


-- =============================================================================
-- Orders
-- =============================================================================

CREATE TABLE orders (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- public identifier for "track my order" links: an id could be guessed one by one
    public_id     uuid          NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    customer_id   bigint        NOT NULL REFERENCES customer (id) ON DELETE RESTRICT,
    status        varchar(20)   NOT NULL DEFAULT 'new'
                  CHECK (status IN ('new', 'confirmed', 'in_production', 'ready',
                                    'out_for_delivery', 'completed', 'cancelled')),
    delivery_type varchar(20)   NOT NULL CHECK (delivery_type IN ('pickup', 'delivery')),
    -- a snapshot of the total at checkout: items total + delivery cost
    total_amount  numeric(10,2) NOT NULL CHECK (total_amount >= 0),
    currency      char(3)       NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),  -- ISO 4217: KGS, EUR ...
    -- the time the order is needed by (pickup or courier arrival)
    desired_at    timestamptz   NOT NULL,
    comment       text,
    created_at    timestamptz   NOT NULL DEFAULT now(),
    updated_at    timestamptz   NOT NULL DEFAULT now()
);
CREATE INDEX orders_customer_id_idx    ON orders (customer_id);
CREATE INDEX orders_status_desired_idx ON orders (status, desired_at);  -- the baker's board

CREATE TABLE order_item (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id       bigint        NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    variant_id     bigint        NOT NULL REFERENCES product_variant (id) ON DELETE RESTRICT,
    quantity       integer       NOT NULL CHECK (quantity > 0),
    price_at_order numeric(10,2) NOT NULL CHECK (price_at_order >= 0),
    -- name snapshots: a product can be renamed, but an old order must stay as it was
    product_name   varchar(150)  NOT NULL,
    variant_label  varchar(100),                 -- "1 kg", "set of 6"
    comment        text,                         -- the inscription on the cake, wishes
    UNIQUE (order_id, variant_id)
);
CREATE INDEX order_item_variant_id_idx ON order_item (variant_id);

CREATE TABLE order_status_history (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id   bigint      NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    status     varchar(20) NOT NULL
               CHECK (status IN ('new', 'confirmed', 'in_production', 'ready',
                                 'out_for_delivery', 'completed', 'cancelled')),
    changed_by bigint      REFERENCES staff_user (id) ON DELETE SET NULL,  -- NULL = the system or the customer
    comment    text,
    changed_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX order_status_history_order_idx ON order_status_history (order_id, changed_at);


-- =============================================================================
-- Payment and delivery
-- =============================================================================

-- An order can have several payments (a deposit + the rest, a refund)
CREATE TABLE payment (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id    bigint        NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
    amount      numeric(10,2) NOT NULL CHECK (amount > 0),
    method      varchar(20)   NOT NULL CHECK (method IN ('cash', 'card', 'transfer', 'qr')),
    status      varchar(20)   NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'paid', 'failed', 'refunded')),
    external_id varchar(100),                    -- the transaction id at the payment provider
    paid_at     timestamptz,
    created_at  timestamptz   NOT NULL DEFAULT now(),
    CONSTRAINT payment_paid_has_date CHECK (status <> 'paid' OR paid_at IS NOT NULL)
);
CREATE INDEX payment_order_id_idx ON payment (order_id);
-- protection against processing the same webhook twice
CREATE UNIQUE INDEX payment_method_external_id_key
    ON payment (method, external_id) WHERE external_id IS NOT NULL;

-- Delivery data: a row exists only for orders with delivery_type = 'delivery'
CREATE TABLE delivery (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id  bigint        NOT NULL UNIQUE REFERENCES orders (id) ON DELETE CASCADE,
    address   text          NOT NULL,
    recipient varchar(100)  NOT NULL,
    phone     varchar(16)   NOT NULL CHECK (phone ~ '^\+[1-9][0-9]{7,14}$'),
    cost      numeric(10,2) NOT NULL DEFAULT 0 CHECK (cost >= 0),
    comment   text                                  -- entrance, floor, intercom code
);


-- =============================================================================
-- Leads (custom order requests)
-- =============================================================================

CREATE TABLE lead (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status             varchar(20)   NOT NULL DEFAULT 'new'
                       CHECK (status IN ('new', 'in_progress', 'converted', 'rejected')),
    customer_id        bigint        REFERENCES customer (id) ON DELETE SET NULL,
    converted_order_id bigint        REFERENCES orders (id)   ON DELETE SET NULL,
    name               varchar(100)  NOT NULL,
    phone              varchar(16)   NOT NULL CHECK (phone ~ '^\+[1-9][0-9]{7,14}$'),
    email              varchar(255)  CHECK (email ~ '^[^@\s]+@[^@\s]+$'),
    comment            text,
    -- custom order fields
    desired_date       date,
    servings           integer       CHECK (servings > 0),
    budget             numeric(10,2) CHECK (budget >= 0),
    decor              varchar(200),
    design_description text,
    created_at         timestamptz   NOT NULL DEFAULT now(),
    updated_at         timestamptz   NOT NULL DEFAULT now()
);
CREATE INDEX lead_phone_idx              ON lead (phone);
CREATE INDEX lead_customer_id_idx        ON lead (customer_id);
CREATE INDEX lead_converted_order_id_idx ON lead (converted_order_id);
CREATE INDEX lead_status_created_idx     ON lead (status, created_at);

-- Reference pictures the customer attached to a request
CREATE TABLE lead_attachment (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lead_id       bigint      NOT NULL REFERENCES lead (id) ON DELETE CASCADE,
    path          text        NOT NULL,
    original_name varchar(255),
    created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX lead_attachment_lead_id_idx ON lead_attachment (lead_id);


-- =============================================================================
-- Reviews
-- =============================================================================

-- A review of the shop as a whole (product_id IS NULL) or of a specific product.
-- Published only after moderation.
CREATE TABLE review (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  bigint       REFERENCES customer (id) ON DELETE SET NULL,
    order_id     bigint       REFERENCES orders (id)   ON DELETE SET NULL,
    product_id   bigint       REFERENCES product (id)  ON DELETE SET NULL,
    author_name  varchar(100) NOT NULL,
    rating       smallint     NOT NULL CHECK (rating BETWEEN 1 AND 5),
    body         text         NOT NULL,
    is_published boolean      NOT NULL DEFAULT false,
    created_at   timestamptz  NOT NULL DEFAULT now()
);
CREATE INDEX review_product_published_idx ON review (product_id) WHERE is_published;
CREATE INDEX review_customer_id_idx       ON review (customer_id);
CREATE INDEX review_order_id_idx          ON review (order_id);


-- =============================================================================
-- Technical tables
-- =============================================================================

-- Outbox: an event is written in the SAME transaction as the business change (for example a
-- new lead). A separate relay process reads the unsent rows, publishes them to the broker
-- and sets published_at. See docs/architecture/.
CREATE TABLE outbox_event (
    id             uuid         PRIMARY KEY,            -- created by the application, also the message id
    type           varchar(100) NOT NULL,               -- what happened: '<entity>.<fact>', e.g. 'lead.created'
    version        integer      NOT NULL CHECK (version > 0),  -- the shape of payload for this type
    payload        jsonb        NOT NULL,               -- the event data (no Decimal or date objects: strings)
    occurred_at    timestamptz  NOT NULL DEFAULT now(), -- when it happened (not when it was sent)
    correlation_id uuid,                                -- the HTTP request that caused it; NULL if none
    published_at   timestamptz,                         -- NULL until the relay has sent it
    attempts       integer      NOT NULL DEFAULT 0 CHECK (attempts >= 0)  -- publish attempts so far
);
-- The relay only reads unsent rows, oldest first: a partial index stays small.
CREATE INDEX outbox_event_unpublished_idx ON outbox_event (occurred_at) WHERE published_at IS NULL;


-- =============================================================================
-- Initial data (in the project it moves into an Alembic migration)
-- =============================================================================

INSERT INTO locale (code) VALUES ('ru'), ('en'), ('fr');
