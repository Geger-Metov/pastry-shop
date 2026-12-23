"""The processed-event table and its repository, against a real PostgreSQL.

Set TEST_DATABASE_URL (for example postgresql+asyncpg://user:password@localhost:5432/notifier_test)
to run them; without it they are skipped. The tests DROP and recreate the table
`processed_event`, so use a database that is only for tests, never the real one.

The schema is created by the real Alembic migration, so the migration is tested too.
"""

import asyncio
import os
import sys
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from notifier.infrastructure.database.session import create_engine, create_sessionmaker
from notifier.infrastructure.persistence.model.processed_event import ProcessedEvent
from notifier.infrastructure.persistence.repositories.processed_event_repo import (
    SqlProcessedEventRepository,
)

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
NOTIFIER_DIR = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.skipif(DATABASE_URL is None, reason="TEST_DATABASE_URL is not set")

EVENT_ID = UUID("3f2a1c9e-0000-4000-8000-00000000c091")


async def alembic(*arguments: str) -> tuple[int, str]:
    """Runs `python -m alembic ...` like a developer would, and returns (exit code, output)."""
    assert DATABASE_URL is not None
    env = {
        **os.environ,
        "PYTHONPATH": str(NOTIFIER_DIR / "src"),
        "DATABASE_URL": DATABASE_URL,
        "RABBITMQ_URL": "amqp://unused:unused@localhost:1/",  # the settings need it; not used
    }
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "alembic",
        *arguments,
        env=env,
        cwd=NOTIFIER_DIR,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    output, _ = await asyncio.wait_for(process.communicate(), timeout=60)
    assert process.returncode is not None
    return process.returncode, output.decode()


@pytest.fixture(scope="session")
async def engine() -> AsyncIterator[AsyncEngine]:
    assert DATABASE_URL is not None
    engine = create_engine(DATABASE_URL)
    async with engine.begin() as connection:
        await connection.execute(text("DROP TABLE IF EXISTS processed_event"))
        await connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    code, output = await alembic("upgrade", "head")
    assert code == 0, output
    yield engine
    await engine.dispose()


@pytest.fixture
async def sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE processed_event"))
    return create_sessionmaker(engine)


async def test_the_migration_matches_the_model() -> None:
    # `alembic check` fails when the models have changes that no migration contains
    code, output = await alembic("check")

    assert code == 0, output
    assert "No new upgrade operations detected" in output


async def test_an_unknown_event_is_not_processed(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    async with sessions() as session:
        assert await SqlProcessedEventRepository(session).is_processed(EVENT_ID) is False


async def test_a_marked_event_is_processed(sessions: async_sessionmaker[AsyncSession]) -> None:
    async with sessions() as session:
        await SqlProcessedEventRepository(session).mark_processed(EVENT_ID, "lead.created")

    # a new session: the row is really saved, not only held by the first session
    async with sessions() as session:
        assert await SqlProcessedEventRepository(session).is_processed(EVENT_ID) is True


async def test_marking_one_event_does_not_mark_the_others(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    async with sessions() as session:
        repository = SqlProcessedEventRepository(session)
        await repository.mark_processed(EVENT_ID, "lead.created")

        assert await repository.is_processed(uuid4()) is False


async def test_the_type_and_the_time_are_saved(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    before = datetime.now(UTC)
    async with sessions() as session:
        await SqlProcessedEventRepository(session).mark_processed(EVENT_ID, "lead.created")

    async with sessions() as session:
        row = await session.get(ProcessedEvent, EVENT_ID)

    assert row is not None
    assert row.event_type == "lead.created"
    assert row.processed_at.tzinfo is not None  # a time zone is stored
    assert abs(row.processed_at - before) < timedelta(seconds=30)


async def test_the_same_event_cannot_be_saved_twice(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    async with sessions() as session:
        await SqlProcessedEventRepository(session).mark_processed(EVENT_ID, "lead.created")

    # the primary key is the protection against two copies handled at the same moment
    async with sessions() as session:
        with pytest.raises(IntegrityError):
            await SqlProcessedEventRepository(session).mark_processed(EVENT_ID, "lead.created")

    async with sessions() as session:
        count: int = (
            await session.execute(text("SELECT count(*) FROM processed_event"))
        ).scalar_one()
    assert count == 1
