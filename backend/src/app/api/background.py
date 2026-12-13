import logging

from fastapi import BackgroundTasks

from app.domain.event import LeadCreated
from app.domain.repository.lead_notifier import LeadNotifier

logger = logging.getLogger(__name__)


class BackgroundLeadNotifier:
    """Adapter: runs the real notifier AFTER the HTTP response is sent.

    FastAPI-specific code stays here, the use case only knows the LeadNotifier port.
    In phase 2 events replace this adapter.
    """

    def __init__(self, background_tasks: BackgroundTasks, notifier: LeadNotifier) -> None:
        self._background_tasks = background_tasks
        self._notifier = notifier

    async def notify(self, lead: LeadCreated) -> None:
        self._background_tasks.add_task(self._run, lead)

    async def _run(self, lead: LeadCreated) -> None:
        try:
            await self._notifier.notify(lead)
        except Exception:
            # the customer already got the answer; log the id only, not personal data
            logger.exception("lead %s: notification failed", lead.lead_id)
