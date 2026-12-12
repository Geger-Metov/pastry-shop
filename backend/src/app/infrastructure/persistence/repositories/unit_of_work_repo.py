from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.event_bus import EventBus


class SqlUnitOfWork:
    """UnitOfWork implementation. Receives THE SAME session as the repositories of this request."""

    def __init__(self, session: AsyncSession, bus: EventBus) -> None:
        self._session = session
        self._bus = bus
        self._events: list = []

    async def commit(self) -> None:
        await self._session.commit()
        for event in self._events:
            self._bus.publish(event)
        self._events.clear()

    def add_event(self, event) -> None:
        self._events.append(event)
