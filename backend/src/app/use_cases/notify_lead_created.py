from app.domain.event import LeadCreated
from app.domain.repository.lead_notifier import LeadNotifier


class NotifyLeadVreated:
    def __init__(self, notifier: LeadNotifier) -> None:
        self.notifier = notifier

    async def handle(self, event: LeadCreated) -> None:
        await self.notifier.notify(event)
