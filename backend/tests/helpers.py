"""Small builders shared by several test modules."""

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.domain.event import LeadCreated
from app.infrastructure.events.serialization import serialize
from app.infrastructure.persistence.model.outbox import OutboxEventModel

_BASE = LeadCreated(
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


def make_lead_created(**overrides: Any) -> LeadCreated:
    return replace(_BASE, **overrides)


def make_outbox_row(**overrides: Any) -> OutboxEventModel:
    """An outbox row in memory (not saved), with the payload of a real `lead.created` event."""
    event_type, version, payload = serialize(make_lead_created())
    fields: dict[str, Any] = {
        "id": UUID("0f6c9a52-4bde-4a7e-9c1f-3b1f3f2a9d10"),
        "type": event_type,
        "version": version,
        "payload": payload,
        "occurred_at": datetime(2026, 12, 9, 14, 21, 5, 123456, tzinfo=UTC),
        "correlation_id": UUID("b5d3c1e0-6f0a-4a43-8d42-2f1a2d6b9a77"),
    }
    return OutboxEventModel(**{**fields, **overrides})
