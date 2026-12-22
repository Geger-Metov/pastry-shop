import asyncio
import logging

from notifier.events import LeadCreatedData
from notifier.notification.port import LeadNotifier

logger = logging.getLogger(__name__)


class CompositeLeadNotifier:
    """Sends through all channels. One failing channel does not stop the others."""

    def __init__(self, notifiers: list[LeadNotifier]) -> None:
        self._notifiers = notifiers

    async def notify(self, lead: LeadCreatedData) -> None:
        results = await asyncio.gather(
            *(notifier.notify(lead) for notifier in self._notifiers),
            return_exceptions=True,
        )
        for notifier, result in zip(self._notifiers, results, strict=True):
            if isinstance(result, Exception):
                logger.error(
                    "lead %s: %s failed: %s",
                    lead.lead_id,
                    type(notifier).__name__,
                    result,
                )


class NullLeadNotifier:
    """No channel is configured: leads are only saved to the database."""

    async def notify(self, lead: LeadCreatedData) -> None:
        return None
