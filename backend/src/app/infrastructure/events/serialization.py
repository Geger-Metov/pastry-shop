from typing import assert_never

from app.domain.event import DomainEvent, LeadCreated
from app.infrastructure.json_type import JsonValue

type SerializedEvent = tuple[str, int, dict[str, JsonValue]]


def lead_created_payload(event: LeadCreated) -> dict[str, JsonValue]:
    return {
        "lead_id": event.lead_id,
        "name": event.name,
        "phone": event.phone,
        "email": event.email,
        "desired_date": event.desired_date.isoformat() if event.desired_date is not None else None,
        "servings": event.servings,
        "budget": format(event.budget, "f") if event.budget is not None else None,
        "decor": event.decor,
        "comment": event.comment,
        "design_description": event.design_description,
    }


def serialize(event: DomainEvent) -> SerializedEvent:
    match event:
        case LeadCreated():
            return "lead.created", 1, lead_created_payload(event)
        case _:
            assert_never(event)
