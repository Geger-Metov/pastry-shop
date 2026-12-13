import logging
from collections.abc import Awaitable, Callable

from app.domain.event import DomainEvent

logger = logging.getLogger(__name__)


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type, list[Callable[..., Awaitable[None]]]] = {}

    def subscribe(self, event_type: type, handler: Callable[..., Awaitable[None]]) -> None:
        self._handlers.setdefault(event_type, []).append(handler)
        # TODO: add create_task()

    async def publish(self, event: DomainEvent) -> None:
        for handler in self._handlers.get(type(event), []):
            try:
                await handler(event)
            except Exception:
                logger.exception(
                    "Handler %s failed for event %s",
                    getattr(handler, "__name__", "unknown"),
                    type(event).__name__,
                )
