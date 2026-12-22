from notifier.events import EventEnvelope
from notifier.notification.port import LeadNotifier


class NotifyLeadCreated:
    def __init__(self, notifier: LeadNotifier) -> None:
        self._notifier = notifier

    async def handle(self, event: EventEnvelope) -> None:
        await self._notifier.notify(event.data)
