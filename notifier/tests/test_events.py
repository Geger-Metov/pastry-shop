"""Can the notifier read the documented `lead.created` message? (events.md, rule 4)"""

import copy
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from notifier.events import EventEnvelope

# the example of docs/architecture/events.md
EXAMPLE: dict[str, Any] = {
    "id": "0f6c9a52-4bde-4a7e-9c1f-3b1f3f2a9d10",
    "type": "lead.created",
    "version": 1,
    "occurred_at": "2026-12-09T14:21:05.123456Z",
    "correlation_id": "b5d3c1e0-6f0a-4a43-8d42-2f1a2d6b9a77",
    "data": {
        "lead_id": 7,
        "name": "Анна",
        "phone": "+996555123456",
        "email": "anna@example.com",
        "desired_date": "2026-12-24",
        "servings": 12,
        "budget": "1500.50",
        "decor": "berries",
        "comment": "No nuts, please",
        "design_description": "Two layers, white cream",
    },
}


def message(**changes: Any) -> bytes:
    """The example with some top-level fields changed, as the bytes a broker delivers."""
    return json.dumps({**copy.deepcopy(EXAMPLE), **changes}).encode()


def message_with_data(**changes: Any) -> bytes:
    return message(data={**EXAMPLE["data"], **changes})


def test_documented_example_is_read_completely() -> None:
    envelope = EventEnvelope.model_validate_json(message())

    assert envelope.id == UUID("0f6c9a52-4bde-4a7e-9c1f-3b1f3f2a9d10")
    assert envelope.type == "lead.created"
    assert envelope.version == 1
    assert envelope.occurred_at == datetime(2026, 12, 9, 14, 21, 5, 123456, tzinfo=UTC)
    assert envelope.correlation_id == UUID("b5d3c1e0-6f0a-4a43-8d42-2f1a2d6b9a77")
    data = envelope.data
    assert data.lead_id == 7
    assert data.name == "Анна"
    assert data.phone == "+996555123456"
    assert data.email == "anna@example.com"
    assert data.desired_date == date(2026, 12, 24)
    assert data.servings == 12
    assert data.budget == Decimal("1500.50")
    assert data.decor == "berries"
    assert data.comment == "No nuts, please"
    assert data.design_description == "Two layers, white cream"


def test_budget_is_a_decimal_not_a_float() -> None:
    envelope = EventEnvelope.model_validate_json(message_with_data(budget="0.10"))

    assert isinstance(envelope.data.budget, Decimal)
    assert envelope.data.budget == Decimal("0.10")  # a float 0.1 would not be exact


def test_all_optional_fields_can_be_null() -> None:
    nulls = dict.fromkeys(
        ["email", "desired_date", "servings", "budget", "decor", "comment", "design_description"]
    )

    envelope = EventEnvelope.model_validate_json(
        message(correlation_id=None, data={**EXAMPLE["data"], **nulls})
    )

    assert envelope.correlation_id is None
    assert envelope.data.email is None
    assert envelope.data.desired_date is None
    assert envelope.data.servings is None
    assert envelope.data.budget is None


def test_unknown_fields_are_ignored() -> None:
    # events.md, rule 1: adding an optional field is not a breaking change
    envelope = EventEnvelope.model_validate_json(
        message(new_envelope_field="x", data={**EXAMPLE["data"], "new_data_field": 1})
    )

    assert envelope.data.lead_id == 7
    assert not hasattr(envelope, "new_envelope_field")
    assert not hasattr(envelope.data, "new_data_field")


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(message(version=2), id="unknown version"),
        pytest.param(message(type="lead.deleted"), id="unknown type"),
        pytest.param(message(id="not-a-uuid"), id="id is not a uuid"),
        pytest.param(message(id=5), id="id is a number"),
        pytest.param(message(correlation_id="abc"), id="correlation id is not a uuid"),
        pytest.param(message(occurred_at="2026-12-09T14:21:05"), id="date without time zone"),
        pytest.param(message(occurred_at="yesterday"), id="date is not a date"),
        pytest.param(message_with_data(budget="12,5"), id="budget with a comma"),
        pytest.param(message_with_data(servings="many"), id="servings is not a number"),
        pytest.param(message_with_data(desired_date="24.12.2026"), id="date in a wrong format"),
        pytest.param(message(data=[]), id="data is not an object"),
        pytest.param(b"not json", id="not json"),
        pytest.param(b"", id="empty body"),
    ],
)
def test_message_that_breaks_the_contract_is_rejected(body: bytes) -> None:
    with pytest.raises(ValidationError):
        EventEnvelope.model_validate_json(body)


@pytest.mark.parametrize("missing", ["name", "phone", "lead_id", "email", "servings", "budget"])
def test_missing_data_field_is_rejected(missing: str) -> None:
    # "string or null" means the key is always there, so a missing key is a bug of the producer
    data = {key: value for key, value in EXAMPLE["data"].items() if key != missing}

    with pytest.raises(ValidationError, match=missing):
        EventEnvelope.model_validate_json(message(data=data))


@pytest.mark.parametrize("missing", ["id", "type", "version", "occurred_at", "correlation_id"])
def test_missing_envelope_field_is_rejected(missing: str) -> None:
    body = {key: value for key, value in EXAMPLE.items() if key != missing}

    with pytest.raises(ValidationError, match=missing):
        EventEnvelope.model_validate_json(json.dumps(body))


def rejected_message_error() -> ValidationError:
    """The error of a message whose budget is wrong and whose name and phone are personal."""
    body = message_with_data(budget="12,5", name="Анна-Секретная", phone="+996555000111")
    with pytest.raises(ValidationError) as error:
        EventEnvelope.model_validate_json(body)
    return error.value


def test_error_text_does_not_contain_personal_data() -> None:
    # a rejected message is logged in phase 6: str() and repr() of its error must stay clean
    error = rejected_message_error()

    for text in (str(error), repr(error), str(error.errors(include_input=False))):
        assert "12,5" not in text
        assert "Секретная" not in text
        assert "+996555000111" not in text
        assert "budget" in text  # but it still says WHERE the problem is


def test_plain_errors_list_repeats_the_input_so_it_must_never_be_logged() -> None:
    # hide_input_in_errors does NOT cover error.errors(): log str(error) or
    # errors(include_input=False) instead
    assert "12,5" in str(rejected_message_error().errors())


def test_envelope_is_immutable() -> None:
    envelope = EventEnvelope.model_validate_json(message())

    with pytest.raises(ValidationError):
        envelope.data.name = "someone else"
