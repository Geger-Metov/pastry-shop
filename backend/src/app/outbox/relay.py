import asyncio
import contextlib
import logging
from datetime import UTC, datetime
from signal import SIGINT, SIGTERM

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_database_settings
from app.infrastructure.database.session import create_sessionmaker
from app.infrastructure.persistence.model import OutboxEventModel
from app.outbox.publisher import EventPublisher, LoggingPublisher

logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 1.0


async def relay_once(
    sessionmaker: async_sessionmaker[AsyncSession],
    publisher: EventPublisher,
    batch_size: int = 50,
) -> int:
    async with sessionmaker() as session:
        rows = (
            (
                await session.execute(
                    select(OutboxEventModel)
                    .where(OutboxEventModel.published_at.is_(None))  # (1) only unsent rows
                    .order_by(OutboxEventModel.occurred_at)  # (2) oldest first
                    .limit(batch_size)  # (3) a batch, not the whole table
                    .with_for_update(skip_locked=True)  # (4) lock them, skip locked ones
                )
            )
            .scalars()
            .all()
        )
        for row in rows:
            try:
                await publisher.publish(row)
            except Exception:
                row.attempts += 1  # (5) failed: stays unsent
                logger.exception("outbox event %s %s: publishing failed", row.type, row.id)
            else:
                row.published_at = datetime.now(UTC)  # (6) sent: mark it
        await session.commit()  # (7) save marks, release locks
        return len(rows)


async def run(
    sessionmaker: async_sessionmaker[AsyncSession],
    publisher: EventPublisher,
    stop: asyncio.Event,
    batch_size: int = 50,
) -> None:
    poll_interval = POLL_INTERVAL_SECONDS
    while not stop.is_set():
        try:
            processed = await relay_once(sessionmaker, publisher, batch_size)
        except Exception:
            logger.exception("relay iteration failed")  # for example, the database is down
            processed = 0
        if processed < batch_size:  # a full batch: go on at once
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=poll_interval)  # sleep 1 second


async def main() -> None:
    engine = create_async_engine(get_database_settings().database_url)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()

    for sig in (SIGINT, SIGTERM):
        loop.add_signal_handler(sig, stop.set)  # Docker sends SIGTERM to stop a container
        try:
            await run(create_sessionmaker(engine), LoggingPublisher(), stop)
        finally:
            await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
