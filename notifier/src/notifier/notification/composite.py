import asyncio
import logging

from notifier.events import LeadCreatedData
from notifier.notification.port import LeadNotifier

logger = logging.getLogger(__name__)


class CompositeLeadNotifier:
    """Sends through all channels. One failing channel does not stop the others."""

    # TODO(phase 6): notify() never raises, because the errors of the channels are only logged.
    # That was right in the core (the form must not fail), but in a consumer it is wrong: a
    # message is acknowledged when the handler returns, so if every channel is down the
    # notification is lost, with no retry and no dead-letter queue. Phase 6 must decide what
    # happens when one channel fails and the other succeeds (a retry would send the e-mail twice).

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
