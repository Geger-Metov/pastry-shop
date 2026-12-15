from collections.abc import Callable

from app.domain.event import LeadCreated
from app.infrastructure.database.types import JsonValue


def create_lead_payload(event: LeadCreated) -> dict[str, JsonValue]:
    return {
        "lead_id": event.lead_id,
        "name": event.name,
        "phone": event.phone,
        "email": event.email,
        "desired_date": event.desired_date.isoformat() if event.desired_date else None,
        "servings": event.servings,
        "budget": str(event.budget) if event.budget is not None else None,
        "decor": event.decor,
        "comment": event.comment,
        "design_description": event.design_description,
    }


serialize: dict[type, tuple[str, int, Callable]] = {
    LeadCreated: ("lead.created", 1, create_lead_payload),
}
