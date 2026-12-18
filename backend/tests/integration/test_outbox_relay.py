"""The relay needs COMMITTED rows and separate connections, so it does not use the `session`
fixture (which rolls back). Each test cleans the table before and after."""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest_asyncio
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.infrastructure.persistence.model.outbox import OutboxEventModel
from app.outbox.relay import relay_once


class RecordingPublisher:
    def __init__(self, *, fail_for: set[UUID] | None = None, delay: float = 0) -> None:
        self.published: list[UUID] = []
        self._fail_for = fail_for or set()
        self._delay = delay

    async def publish(self, row: OutboxEventModel) -> None:
        await asyncio.sleep(self._delay)
        if row.id in self._fail_for:
            raise RuntimeError("broker is down")
        self.published.append(row.id)


class BlockingPublisher(RecordingPublisher):
    """Waits inside publish() until the test opens the gate: it keeps its rows locked."""

    def __init__(self) -> None:
        super().__init__()
        self.started = asyncio.Event()
        self.gate = asyncio.Event()

    async def publish(self, row: OutboxEventModel) -> None:
        self.started.set()
        await self.gate.wait()
        await super().publish(row)


@pytest_asyncio.fixture
async def sessionmaker(engine: AsyncEngine) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    maker = async_sessionmaker(engine, expire_on_commit=False)
    async with maker.begin() as session:
        await session.execute(delete(OutboxEventModel))
    yield maker
    async with maker.begin() as session:
        await session.execute(delete(OutboxEventModel))


async def add_rows(
    maker: async_sessionmaker[AsyncSession], count: int, **fields: object
) -> list[UUID]:
    rows = [
        OutboxEventModel(type="lead.created", version=1, payload={"lead_id": n}, **fields)
        for n in range(count)
    ]
    async with maker.begin() as session:  # a real commit
        session.add_all(rows)
    return [row.id for row in rows]


async def load(maker: async_sessionmaker[AsyncSession]) -> dict[UUID, OutboxEventModel]:
    async with maker() as session:
        return {row.id: row for row in (await session.execute(select(OutboxEventModel))).scalars()}


async def test_unsent_rows_are_published_and_marked(
    sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    ids = await add_rows(sessionmaker, 3)
    publisher = RecordingPublisher()

    processed = await relay_once(sessionmaker, publisher)

    assert processed == 3
    assert sorted(publisher.published) == sorted(ids)
    rows = await load(sessionmaker)
    assert all(row.published_at is not None for row in rows.values())


async def test_empty_table_returns_zero(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    assert await relay_once(sessionmaker, RecordingPublisher()) == 0


async def test_published_rows_are_ignored(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    await add_rows(sessionmaker, 2, published_at=datetime.now(UTC))
    publisher = RecordingPublisher()

    assert await relay_once(sessionmaker, publisher) == 0
    assert publisher.published == []


async def test_oldest_rows_go_first_and_batch_size_is_respected(
    sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    now = datetime.now(UTC)
    async with sessionmaker.begin() as session:
        rows = [
            OutboxEventModel(
                type="lead.created",
                version=1,
                payload={},
                occurred_at=now - timedelta(minutes=minutes),
            )
            for minutes in (1, 3, 2)  # inserted in a mixed order
        ]
        session.add_all(rows)
    oldest_first = [rows[1].id, rows[2].id, rows[0].id]
    publisher = RecordingPublisher()

    processed = await relay_once(sessionmaker, publisher, batch_size=2)

    assert processed == 2
    assert publisher.published == oldest_first[:2]


async def test_failed_row_stays_unsent_and_is_retried(
    sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    bad, good = await add_rows(sessionmaker, 2)
    failing = RecordingPublisher(fail_for={bad})

    await relay_once(sessionmaker, failing)

    rows = await load(sessionmaker)
    assert rows[bad].published_at is None
    assert rows[bad].attempts == 1
    assert rows[good].published_at is not None  # one bad row does not stop the others

    retry = RecordingPublisher()
    assert await relay_once(sessionmaker, retry) == 1  # only the failed row is left
    assert retry.published == [bad]
    assert (await load(sessionmaker))[bad].published_at is not None


async def test_second_relay_skips_rows_locked_by_the_first_and_does_not_wait(
    sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    await add_rows(sessionmaker, 10)
    first = BlockingPublisher()
    second = RecordingPublisher()

    first_task = asyncio.create_task(relay_once(sessionmaker, first, batch_size=5))
    try:
        await asyncio.wait_for(first.started.wait(), timeout=2)  # the first relay holds 5 locks
        # without SKIP LOCKED this call would wait for the first transaction and time out
        processed_second = await asyncio.wait_for(
            relay_once(sessionmaker, second, batch_size=5), timeout=2
        )
    finally:
        first.gate.set()  # always release the first relay, even if the test fails
    processed_first = await first_task

    assert (processed_first, processed_second) == (5, 5)
    all_ids = first.published + second.published
    assert len(all_ids) == len(set(all_ids)) == 10  # nothing published twice


async def test_two_relays_running_together_never_publish_a_row_twice(
    sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    await add_rows(sessionmaker, 30)
    first, second = RecordingPublisher(delay=0.005), RecordingPublisher(delay=0.005)

    async def drain(publisher: RecordingPublisher) -> None:
        while await relay_once(sessionmaker, publisher, batch_size=4):
            pass

    await asyncio.gather(drain(first), drain(second))

    all_ids = first.published + second.published
    assert len(all_ids) == len(set(all_ids)) == 30
    assert all(row.published_at is not None for row in (await load(sessionmaker)).values())
