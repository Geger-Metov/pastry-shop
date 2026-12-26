"""The table `sent_notification` and its repository, against a real PostgreSQL.

Set TEST_DATABASE_URL (for example postgresql+asyncpg://user:password@localhost:5432/notifier_test)
to run them; without it they are skipped. The tests DROP and recreate the tables of the
notifier, so use a database that is only for tests, never the real one.

The schema is created by the real Alembic migrations, so the migrations are tested too.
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
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from notifier.infrastructure.database.session import create_engine, create_sessionmaker
from notifier.infrastructure.persistence.model.sent_notification import SentNotification
from notifier.infrastructure.persistence.repositories.sent_notification_repo import (
    SqlSentNotificationRepository,
)

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
NOTIFIER_DIR = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.skipif(DATABASE_URL is None, reason="TEST_DATABASE_URL is not set")

EVENT = UUID("3f2a1c9e-0000-4000-8000-00000000c091")
OTHER_EVENT = UUID("8b7d0000-0000-4000-8000-00000000e040")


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
        for table in ("sent_notification", "processed_event", "alembic_version"):
            await connection.execute(text(f"DROP TABLE IF EXISTS {table}"))
    code, output = await alembic("upgrade", "head")
    assert code == 0, output
    yield engine
    await engine.dispose()


@pytest.fixture
async def sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE sent_notification"))
    return create_sessionmaker(engine)


@pytest.fixture
def repository(sessions: async_sessionmaker[AsyncSession]) -> SqlSentNotificationRepository:
    return SqlSentNotificationRepository(sessions)


@pytest.mark.usefixtures("engine")  # the schema must exist before `alembic check` looks at it
async def test_the_migrations_match_the_model() -> None:
    # `alembic check` fails when the models have changes that no migration contains
    code, output = await alembic("check")

    assert code == 0, output
    assert "No new upgrade operations detected" in output


async def test_an_unknown_event_has_no_sent_channels(
    repository: SqlSentNotificationRepository,
) -> None:
    assert await repository.sent_channels(EVENT) == set()


async def test_a_marked_channel_is_found(repository: SqlSentNotificationRepository) -> None:
    await repository.mark_sent(EVENT, "telegram")

    assert await repository.sent_channels(EVENT) == {"telegram"}


async def test_one_event_can_have_several_channels(
    repository: SqlSentNotificationRepository,
) -> None:
    await repository.mark_sent(EVENT, "telegram")
    await repository.mark_sent(EVENT, "email")

    assert await repository.sent_channels(EVENT) == {"telegram", "email"}


async def test_the_channels_of_other_events_are_not_mixed_in(
    repository: SqlSentNotificationRepository,
) -> None:
    # the most important test: if the query forgets the event id, every event after the first
    # would look "already sent" and nobody would get a message again
    await repository.mark_sent(EVENT, "telegram")
    await repository.mark_sent(OTHER_EVENT, "email")

    assert await repository.sent_channels(EVENT) == {"telegram"}
    assert await repository.sent_channels(OTHER_EVENT) == {"email"}
    assert await repository.sent_channels(uuid4()) == set()


async def test_the_row_is_really_saved(
    repository: SqlSentNotificationRepository, sessions: async_sessionmaker[AsyncSession]
) -> None:
    before = datetime.now(UTC)

    await repository.mark_sent(EVENT, "telegram")

    # read with a separate session and raw SQL: the repository did not only keep it in memory
    async with sessions() as session:
        row = await session.get(SentNotification, (EVENT, "telegram"))
    assert row is not None
    assert row.sent_at is not None
    assert row.sent_at.tzinfo is not None  # a time zone is stored
    assert abs(row.sent_at - before) < timedelta(seconds=30)


async def test_marking_the_same_channel_twice_is_harmless(
    repository: SqlSentNotificationRepository, sessions: async_sessionmaker[AsyncSession]
) -> None:
    # two copies of one event can be handled at the same moment; the second write must not fail
    await repository.mark_sent(EVENT, "telegram")
    await repository.mark_sent(EVENT, "telegram")

    async with sessions() as session:
        count: int = (
            await session.execute(text("SELECT count(*) FROM sent_notification"))
        ).scalar_one()
    assert count == 1


@pytest.mark.usefixtures("engine")
async def test_the_migrations_go_back_and_forth() -> None:
    code, output = await alembic("downgrade", "-1")
    assert code == 0, output
    code, output = await alembic("upgrade", "head")
    assert code == 0, output
