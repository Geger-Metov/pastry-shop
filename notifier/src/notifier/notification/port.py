from typing import Protocol

from notifier.events import LeadCreatedData


class LeadNotifier(Protocol):
    async def notify(self, lead: LeadCreatedData) -> None: ...
