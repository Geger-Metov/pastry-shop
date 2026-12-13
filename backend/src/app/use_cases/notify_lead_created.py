from app.domain.event import LeadCreated
from app.domain.repository.lead_notifier import LeadNotifier


class NotifyLeadCreated:
    def __init__(self, notifier: LeadNotifier) -> None:
        self._notifier = notifier

    async def handle(self, event: LeadCreated) -> None:
        await self._notifier.notify(event)
