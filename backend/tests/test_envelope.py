"""The contract test of the message envelope: it must match docs/architecture/events.md."""

import json
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

from app.outbox.envelope import build_envelope, encode_envelope
from tests.helpers import make_outbox_row

# the fields of the envelope in events.md, and nothing else (the relay's own columns stay inside)
DOCUMENTED_FIELDS = {"id", "type", "version", "occurred_at", "correlation_id", "data"}


def test_envelope_has_exactly_the_documented_fields() -> None:
    envelope = build_envelope(make_outbox_row())

    assert set(envelope) == DOCUMENTED_FIELDS


def test_envelope_does_not_expose_relay_columns() -> None:
    row = make_outbox_row(attempts=3, published_at=datetime.now(UTC))

    assert "attempts" not in build_envelope(row)
    assert "published_at" not in build_envelope(row)


def test_envelope_values() -> None:
    row = make_outbox_row()

    envelope = build_envelope(row)

    assert envelope["id"] == "0f6c9a52-4bde-4a7e-9c1f-3b1f3f2a9d10"
    assert envelope["type"] == "lead.created"
    assert envelope["version"] == 1
    assert envelope["correlation_id"] == "b5d3c1e0-6f0a-4a43-8d42-2f1a2d6b9a77"
    assert envelope["data"] == row.payload


def test_missing_correlation_id_is_null() -> None:
    assert build_envelope(make_outbox_row(correlation_id=None))["correlation_id"] is None


def test_ids_are_plain_strings() -> None:
    envelope = build_envelope(make_outbox_row())

    assert isinstance(envelope["id"], str)
    assert UUID(str(envelope["id"]))  # a valid UUID in text form


def test_occurred_at_is_utc_with_z_suffix() -> None:
    envelope = build_envelope(make_outbox_row())

    assert envelope["occurred_at"] == "2026-12-09T14:21:05.123456Z"


def test_occurred_at_from_another_time_zone_is_converted_to_utc() -> None:
    local = datetime(2026, 12, 9, 20, 21, 5, tzinfo=timezone(timedelta(hours=6)))  # Bishkek

    envelope = build_envelope(make_outbox_row(occurred_at=local))

    assert envelope["occurred_at"] == "2026-12-09T14:21:05Z"


def test_encoded_envelope_is_compact_json_that_decodes_to_the_same_data() -> None:
    row = make_outbox_row()

    encoded = encode_envelope(row)

    assert json.loads(encoded) == build_envelope(row)
    assert b'": ' not in encoded  # compact: no spaces after the separators
    assert b'", ' not in encoded


def test_non_ascii_text_survives_encoding() -> None:
    row = make_outbox_row()

    decoded = json.loads(encode_envelope(row))

    assert decoded["data"]["name"] == "Анна"


def test_every_documented_lead_created_field_is_in_data() -> None:
    row = make_outbox_row()

    documented = {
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

    assert set(build_envelope(row)["data"]) == documented  # type: ignore[arg-type]
