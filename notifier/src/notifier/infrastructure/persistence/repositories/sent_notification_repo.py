from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from notifier.infrastructure.persistence.model.sent_notification import SentNotification


class SentNotificationRepository(Protocol):
    async def sent_channels(self, event_id: UUID) -> set[str]: ...

    async def mark_sent(self, event_id: UUID, channel: str) -> None: ...


class SqlSentNotificationRepository:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def sent_channels(self, event_id: UUID) -> set[str]:
        async with self._sessions() as session:
            stmt = select(SentNotification.channel).where(SentNotification.event_id == event_id)
            res = await session.execute(stmt)
            result = set(res.scalars())
            return result

    async def mark_sent(self, event_id: UUID, channel: str) -> None:
        async with self._sessions() as session:
            stmt = (
                insert(SentNotification)
                .values(event_id=event_id, channel=channel)
                .on_conflict_do_nothing()
            )
            await session.execute(stmt)
            await session.commit()
