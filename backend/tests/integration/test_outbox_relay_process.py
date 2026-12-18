"""Starts the real relay process: logging, SIGTERM handling and the database connection."""

import asyncio
import os
import signal
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.persistence.model.outbox import OutboxEventModel
from tests.integration.test_outbox_relay import add_rows, sessionmaker  # noqa: F401


async def wait_until_published(maker: async_sessionmaker[AsyncSession]) -> None:
    while True:
        async with maker() as session:
            row = (await session.execute(select(OutboxEventModel))).scalars().one()
        if row.published_at is not None:
            return
        await asyncio.sleep(0.1)


async def test_relay_process_publishes_logs_and_stops_cleanly_on_sigterm(
    sessionmaker: async_sessionmaker[AsyncSession],  # noqa: F811
) -> None:
    (row_id,) = await add_rows(sessionmaker, 1)
    environment = {**os.environ, "DATABASE_URL": os.environ["TEST_DATABASE_URL"]}
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.outbox.relay",
        env=environment,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    try:
        async with asyncio.timeout(15):
            await wait_until_published(sessionmaker)
        process.send_signal(signal.SIGTERM)  # what Docker sends to stop a container
        output, _ = await asyncio.wait_for(process.communicate(), timeout=10)
    finally:
        if process.returncode is None:
            process.kill()

    text = output.decode()
    assert process.returncode == 0  # a clean stop, not "killed by signal 15"
    assert f"outbox event lead.created {row_id}" in text  # the INFO line is really shown
    assert "lead_id" not in text  # the payload is never logged
