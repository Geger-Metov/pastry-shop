from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from notifier.infrastructure.persistence.model.processed_event import ProcessedEvent


class ProcessedEventRepository(Protocol):
    async def is_processed(self, event_id: UUID) -> bool: ...

    async def mark_processed(self, event_id: UUID, event_type: str) -> None: ...


class SqlProcessedEventRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def is_processed(self, event_id: UUID) -> bool:
        res = (
            await self._session.execute(
                select(ProcessedEvent).where(ProcessedEvent.event_id == event_id)
            )
        ).scalar()

        return res is not None

    async def mark_processed(self, event_id: UUID, event_type: str) -> None:
        # processed_at is filled by the database (server_default now())
        self._session.add(ProcessedEvent(event_id=event_id, event_type=event_type))
        await self._session.commit()
