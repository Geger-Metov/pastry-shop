"""The messages the notifier reads. The contract is docs/architecture/events.md."""

from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict


class LeadCreatedData(BaseModel):
    """The `data` of `lead.created` version 1."""

    # no extra="forbid": consumers must ignore fields they do not know (events.md, rule 1)
    # hide_input_in_errors: an error must not repeat the value, it can be a name or a phone
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    lead_id: int
    name: str
    phone: str
    email: str | None
    desired_date: date | None
    servings: int | None
    budget: Decimal | None
    decor: str | None
    comment: str | None
    design_description: str | None


class EventEnvelope(BaseModel):
    """One message: the same outer shape for every event, the payload is in `data`."""

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    id: UUID
    type: Literal["lead.created"]
    version: Literal[1]
    occurred_at: AwareDatetime
    correlation_id: UUID | None
    data: LeadCreatedData
