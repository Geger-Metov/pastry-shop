from typing import Protocol

from notifier.events import LeadCreatedData


class Channel(Protocol):
    @property
    def name(self) -> str: ...

    async def notify(self, lead: LeadCreatedData) -> None: ...
