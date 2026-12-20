"""The outbox relay: reads unsent rows from `outbox_event` and publishes them.

Run it as a separate process from the same image as the API:

    python -m app.outbox.relay
"""

import asyncio
import contextlib
import logging
from datetime import UTC, datetime
from signal import SIGINT, SIGTERM

from faststream.rabbit import RabbitBroker
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_broker_settings, get_database_settings
from app.infrastructure.database.session import create_engine, create_sessionmaker
from app.infrastructure.persistence.model import OutboxEventModel
from app.outbox.publisher import EventPublisher
from app.outbox.rabbitmq import RabbitMQPublisher
from app.outbox.topology import declare_topology

logger = logging.getLogger(__name__)

BATCH_SIZE = 50
POLL_INTERVAL_SECONDS = 1.0


async def relay_once(
    sessionmaker: async_sessionmaker[AsyncSession],
    publisher: EventPublisher,
    batch_size: int = BATCH_SIZE,
) -> int:
    """Publish one batch of unsent rows in ONE transaction. Returns how many rows it took."""
    async with sessionmaker() as session:
        rows = (
            (
                await session.execute(
                    select(OutboxEventModel)
                    .where(OutboxEventModel.published_at.is_(None))
                    .order_by(OutboxEventModel.occurred_at)
                    .limit(batch_size)
                    .with_for_update(skip_locked=True)
                    # lock the rows for this transaction; skip the rows another relay has locked
                )
            )
            .scalars()
            .all()
        )
        for row in rows:
            try:
                await publisher.publish(row)
            except Exception:
                row.attempts += 1  # the row stays unsent and is tried again later
                logger.exception("outbox event %s %s: publishing failed", row.type, row.id)
            else:
                row.published_at = datetime.now(UTC)
        await session.commit()  # saves the marks and releases the locks
        return len(rows)


async def run(
    sessionmaker: async_sessionmaker[AsyncSession],
    publisher: EventPublisher,
    stop: asyncio.Event,
    *,
    batch_size: int = BATCH_SIZE,
    poll_interval: float = POLL_INTERVAL_SECONDS,
) -> None:
    """Call relay_once until `stop` is set. Sleep when there is nothing to do."""
    while not stop.is_set():
        try:
            processed = await relay_once(sessionmaker, publisher, batch_size)
        except Exception:
            logger.exception("relay iteration failed")  # for example, the database is down
            processed = 0
        if processed < batch_size:  # after a full batch there is probably more work: no sleep
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(
                    stop.wait(), timeout=poll_interval
                )  # sleep, but wake up at once if `stop` is set


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )  # without this the INFO lines of the relay are not shown
    broker_settings = get_broker_settings()
    engine = create_engine(get_database_settings().database_url)  # pool_pre_ping: long-running
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()

    for sig in (SIGINT, SIGTERM):
        loop.add_signal_handler(sig, stop.set)  # Docker sends SIGTERM to stop a container
    try:
        async with RabbitBroker(broker_settings.rabbitmq_url.get_secret_value()) as broker:
            await declare_topology(broker)
            await run(create_sessionmaker(engine), RabbitMQPublisher(broker), stop)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
