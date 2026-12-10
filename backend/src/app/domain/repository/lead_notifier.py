from typing import Protocol

from app.domain.lead import Lead


class LeadNotifier(Protocol):
    async def notify(self, lead: Lead) -> None: ...
