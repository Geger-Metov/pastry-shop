from app.domain.event import LeadCreated
from app.use_cases.notify_lead_created import NotifyLeadCreated
from tests.helpers import make_lead_created


class FakeNotifier:
    def __init__(self) -> None:
        self.notified: list[LeadCreated] = []

    async def notify(self, lead: LeadCreated) -> None:
        self.notified.append(lead)


async def test_handler_passes_the_event_to_the_notifier() -> None:
    notifier = FakeNotifier()
    event = make_lead_created()

    await NotifyLeadCreated(notifier).handle(event)

    assert notifier.notified == [event]
