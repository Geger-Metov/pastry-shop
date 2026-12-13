import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from app.domain.event import LeadCreated
from app.domain.lead import Lead, NewLead
from app.domain.money import Money
from app.domain.phone import normalize_phone
from app.domain.repository.lead import LeadRepository
from app.domain.repository.lead_notifier import LeadNotifier
from app.domain.repository.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)


class LeadInputError(ValueError):
    """Invalid lead data. field is the form field name (for the message under the field)."""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


@dataclass(frozen=True, slots=True)
class CreateLeadCommand:
    """Input from the client. The phone is exactly as the user typed it (not yet E.164)."""

    name: str
    phone: str
    email: str | None = None
    comment: str | None = None
    desired_date: date | None = None
    servings: int | None = None
    budget: Money | None = None
    decor: str | None = None
    design_description: str | None = None


class CreateLead:
    """Use case "customer submits a lead": validate, normalize, save, commit, notify."""

    def __init__(
        self,
        leads: LeadRepository,
        uow: UnitOfWork,
        notifier: LeadNotifier,
        *,
        default_country_code: str | None,
        today: Callable[[], date] = date.today,  # overridden in tests
    ) -> None:
        self._leads = leads
        self._uow = uow
        self._notifier = notifier
        self._default_country_code = default_country_code
        self._today = today

    async def execute(self, command: CreateLeadCommand) -> Lead:
        try:
            phone = normalize_phone(command.phone, self._default_country_code)
        except ValueError as exc:
            raise LeadInputError("Invalid phone number", field="phone") from exc

        if command.desired_date is not None and command.desired_date < self._today():
            raise LeadInputError("Date cannot be in the past", field="desired_date")

        try:
            new_lead = NewLead(
                name=command.name,
                phone=phone,
                email=command.email,
                comment=command.comment,
                desired_date=command.desired_date,
                servings=command.servings,
                budget=command.budget,
                decor=command.decor,
                design_description=command.design_description,
            )
        except ValueError as exc:  # domain rules not caught by the API schema
            raise LeadInputError(str(exc)) from exc

        lead = await self._leads.add(new_lead)
        lead_created = LeadCreated(
            lead_id=lead.id,
            name=lead.name,
            phone=lead.phone,
            email=lead.email,
            desired_date=lead.desired_date,
            servings=lead.servings,
            budget=lead.budget,
            decor=lead.decor,
            comment=lead.comment,
            design_description=lead.design_description,
        )
        #
        self._uow.add_event(lead_created)
        await self._uow.commit()  # one lead, one commit, and only after a successful add
        # The lead is already saved: a notification problem must not fail the request
        try:
            await self._notifier.notify(lead_created)
        except Exception:
            logger.exception("lead %s: notification failed", lead_created.lead_id)
        return lead
