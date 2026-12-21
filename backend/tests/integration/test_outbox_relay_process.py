"""Starts the real relay process: settings, logging, SIGTERM handling, database and broker.

The tests that need RabbitMQ are skipped when TEST_RABBITMQ_URL is not set.
"""

import asyncio
import json
import os
import signal
import sys

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.persistence.model.outbox import OutboxEventModel
from tests.integration.test_outbox_relay import add_rows, sessionmaker  # noqa: F401
from tests.integration.test_rabbitmq import RABBITMQ_URL, Rabbit, rabbit  # noqa: F401

needs_broker = pytest.mark.skipif(RABBITMQ_URL is None, reason="TEST_RABBITMQ_URL is not set")


async def wait_until_published(maker: async_sessionmaker[AsyncSession]) -> None:
    while True:
        async with maker() as session:
            row = (await session.execute(select(OutboxEventModel))).scalars().one()
        if row.published_at is not None:
            return
        await asyncio.sleep(0.1)


def relay_environment(**changes: str) -> dict[str, str]:
    environment = {**os.environ, "DATABASE_URL": os.environ["TEST_DATABASE_URL"]}
    environment.pop("RABBITMQ_URL", None)
    return {**environment, **changes}


@needs_broker
async def test_relay_process_publishes_to_the_broker_and_stops_cleanly_on_sigterm(
    sessionmaker: async_sessionmaker[AsyncSession],  # noqa: F811
    rabbit: Rabbit,  # noqa: F811
) -> None:
    assert RABBITMQ_URL is not None
    (row_id,) = await add_rows(sessionmaker, 1)
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.outbox.relay",
        env=relay_environment(RABBITMQ_URL=RABBITMQ_URL),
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
    assert f"published lead.created {row_id}" in text  # the INFO line is really shown
    assert "lead_id" not in text  # the payload is never logged

    message = await rabbit.queue.get(timeout=5)  # and the event is really in the queue
    assert json.loads(message.body)["id"] == str(row_id)
    await message.ack()


async def test_relay_process_refuses_to_start_without_a_broker_url() -> None:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.outbox.relay",
        env=relay_environment(),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    output, _ = await asyncio.wait_for(process.communicate(), timeout=20)

    assert process.returncode != 0  # fail early with a clear error, not a hang
    assert "rabbitmq_url" in output.decode()


@needs_broker
async def test_relay_process_does_not_print_the_broker_password_on_a_connection_error() -> None:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.outbox.relay",
        env=relay_environment(RABBITMQ_URL="amqp://shop:Sup3rSecret@localhost:1/"),  # nobody there
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    output, _ = await asyncio.wait_for(process.communicate(), timeout=30)

    assert process.returncode != 0  # Docker restarts the container
    assert "Sup3rSecret" not in output.decode()
