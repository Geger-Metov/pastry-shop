from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.event import DomainEvent
from app.infrastructure.event_bus import EventBus
from app.infrastructure.persistence.outbox import to_outbox_event


class SqlUnitOfWork:
    """UnitOfWork implementation. Receives THE SAME session as the repositories of this request."""

    def __init__(
        self, session: AsyncSession, bus: EventBus, correlation_id: UUID | None = None
    ) -> None:
        self._session = session
        self._bus = bus
        self._correlation_id = correlation_id
        self._events: list[DomainEvent] = []

    async def commit(self) -> None:
        for event in self._events:
            self._session.add(to_outbox_event(event, self._correlation_id))
        await self._session.commit()
        events, self._events = self._events, []
        for event in events:
            await self._bus.publish(event)

    def add_event(self, event: DomainEvent) -> None:
        self._events.append(event)
