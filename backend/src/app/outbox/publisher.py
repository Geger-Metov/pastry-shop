import logging
from typing import Protocol

from app.infrastructure.persistence.model.outbox import OutboxEventModel

logger = logging.getLogger(__name__)


class EventPublisher(Protocol):
    """Sends one outbox row to the outside world. Raises an exception if that fails."""

    async def publish(self, row: OutboxEventModel) -> None: ...


class LoggingPublisher:
    """Phase 3: nothing is sent yet, only the type and the id are logged (never the payload)."""

    async def publish(self, row: OutboxEventModel) -> None:
        logger.info("outbox event %s %s", row.type, row.id)
