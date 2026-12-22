"""Small builders shared by several test modules."""

from dataclasses import replace
from typing import Any

from notifier.events import LeadCreatedData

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
    return replace(_BASE, **overrides)
