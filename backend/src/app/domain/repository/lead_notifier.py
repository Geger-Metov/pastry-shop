from typing import Protocol

from app.domain.event import LeadCreated


class LeadNotifier(Protocol):
    async def notify(self, lead: LeadCreated) -> None: ...
