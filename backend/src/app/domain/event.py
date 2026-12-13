from dataclasses import dataclass
from datetime import date

from app.domain.money import Money

type DomainEvent = LeadCreated


@dataclass(frozen=True, slots=True)
class LeadCreated:
    lead_id: int
    name: str
    phone: str
    email: str | None
    desired_date: date | None
    servings: int | None
    budget: Money | None
    decor: str | None
    comment: str | None
    design_description: str | None
