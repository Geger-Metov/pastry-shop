"""Small builders shared by several test modules."""

from dataclasses import replace
from typing import Any

from app.domain.event import LeadCreated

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
