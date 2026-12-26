"""Small builders shared by several test modules."""

import copy
import json
from typing import Any
from uuid import UUID

from notifier.events import EventEnvelope, LeadCreatedData

_BASE = LeadCreatedData(
    lead_id=7,
    name="Анна",
    phone="+996555123456",
    email=None,
    desired_date=None,
    servings=None,
    budget=None,
    decor=None,
    comment=None,
    design_description=None,
)


def make_lead_created(**overrides: Any) -> LeadCreatedData:
    return _BASE.model_copy(update=overrides)


EXAMPLE: dict[str, Any] = {
    "id": "0f6c9a52-4bde-4a7e-9c1f-3b1f3f2a9d10",
    "type": "lead.created",
    "version": 1,
    "occurred_at": "2026-12-09T14:21:05.123456Z",
    "correlation_id": None,
    "data": {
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
    },
}
EXAMPLE_EVENT_ID = UUID(EXAMPLE["id"])


def make_body(**changes: Any) -> bytes:
    """The JSON of a `lead.created` event as it comes from the broker."""
    return json.dumps({**copy.deepcopy(EXAMPLE), **changes}).encode()


def make_envelope(**changes: Any) -> EventEnvelope:
    return EventEnvelope.model_validate_json(make_body(**changes))
