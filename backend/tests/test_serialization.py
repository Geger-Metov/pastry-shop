from datetime import date
from decimal import Decimal
from uuid import UUID

from app.infrastructure.events.serialization import lead_created_payload, serialize
from app.infrastructure.persistence.outbox import to_outbox_event
from tests.helpers import make_lead_created

# The fields documented in docs/architecture/events.md for `lead.created` (version 1).
# If you change this set, change events.md first: it is the contract with the consumers.
DOCUMENTED_FIELDS = {
    "lead_id",
    "name",
    "phone",
    "email",
    "desired_date",
    "servings",
    "budget",
    "decor",
    "comment",
    "design_description",
}


def test_payload_has_exactly_the_documented_fields() -> None:
    assert set(lead_created_payload(make_lead_created())) == DOCUMENTED_FIELDS


def test_payload_with_only_required_fields() -> None:
    assert lead_created_payload(make_lead_created()) == {
        "lead_id": 7,
        "name": "Анна",
        "phone": "+996555123456",
        "email": None,
        "desired_date": None,
        "servings": None,
        "budget": None,
        "decor": None,
        "comment": None,
        "design_description": None,
    }


def test_payload_with_all_fields() -> None:
    event = make_lead_created(
        email="anna@example.com",
        desired_date=date(2099, 1, 1),
        servings=12,
        budget=Decimal("7500.50"),
        decor="Ягоды",
        comment="Без орехов",
        design_description="Двухъярусный торт",
    )

    assert lead_created_payload(event) == {
        "lead_id": 7,
        "name": "Анна",
        "phone": "+996555123456",
        "email": "anna@example.com",
        "desired_date": "2099-01-01",
        "servings": 12,
        "budget": "7500.50",
        "decor": "Ягоды",
        "comment": "Без орехов",
        "design_description": "Двухъярусный торт",
    }


def test_zero_budget_is_a_string_not_none() -> None:
    assert lead_created_payload(make_lead_created(budget=Decimal(0)))["budget"] == "0"


def test_budget_never_uses_exponent_notation() -> None:
    # str(Decimal("1E+3")) would give "1E+3", which a consumer does not expect
    assert lead_created_payload(make_lead_created(budget=Decimal("1E+3")))["budget"] == "1000"


def test_serialize_returns_type_version_and_payload() -> None:
    event = make_lead_created()

    type_, version, payload = serialize(event)

    assert (type_, version) == ("lead.created", 1)
    assert payload == lead_created_payload(event)


def test_outbox_row_for_a_lead_created_event() -> None:
    correlation_id = UUID("b5d3c1e0-6f0a-4a43-8d42-2f1a2d6b9a77")

    row = to_outbox_event(make_lead_created(), correlation_id)

    assert row.type == "lead.created"
    assert row.version == 1
    assert row.payload["name"] == "Анна"
    assert row.correlation_id == correlation_id
    assert row.published_at is None  # not sent yet; the column default sets attempts to 0


def test_outbox_row_without_a_correlation_id() -> None:
    assert to_outbox_event(make_lead_created(), None).correlation_id is None
