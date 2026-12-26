"""The consumer against a REAL RabbitMQ.

Set TEST_RABBITMQ_URL (for example amqp://user:password@localhost:5672/) to run them; without it
they are skipped. The tests DELETE the real queues notifier.lead-created and its dead-letter
queue, so never point them at a broker that holds real events.
"""

import asyncio
import os
from collections.abc import AsyncIterator, Callable

import aio_pika
import pytest
import pytest_asyncio
from faststream import FastStream
from faststream.rabbit import RabbitBroker
from pydantic import SecretStr

from notifier.app import create_app
from notifier.core.config import NotifierSettings
from notifier.topology import (
    EVENTS_EXCHANGE,
    LEAD_CREATED_KEY,
    NOTIFIER_DLQ,
    NOTIFIER_QUEUE,
)
from tests.fakes import InMemorySentNotifications, RecordingChannel
from tests.helpers import make_body

RABBITMQ_URL = os.environ.get("TEST_RABBITMQ_URL")

pytestmark = pytest.mark.skipif(RABBITMQ_URL is None, reason="TEST_RABBITMQ_URL is not set")


async def wait_until(condition: Callable[[], bool]) -> None:
    """Messages arrive a moment after they are published: check again and again."""
    async with asyncio.timeout(5):
        while True:
            if condition():
                return
            await asyncio.sleep(0.05)


async def delete_queues() -> None:
    assert RABBITMQ_URL is not None
    connection = await aio_pika.connect_robust(RABBITMQ_URL)
    async with connection:
        channel = await connection.channel()
        for name in (NOTIFIER_QUEUE, NOTIFIER_DLQ):
            await channel.queue_delete(name)


class Env:
    def __init__(self, app: FastStream, channel: RecordingChannel, publisher: RabbitBroker):
        self.app = app
        self.channel = channel
        self.publisher = publisher

    async def publish(self, payload: bytes) -> None:
        await self.publisher.publish(
            payload,
            exchange=EVENTS_EXCHANGE,
            routing_key=LEAD_CREATED_KEY,
            persist=True,
            content_type="application/json",
        )

    async def queue_sizes(self) -> tuple[int, int]:
        assert RABBITMQ_URL is not None
        connection = await aio_pika.connect_robust(RABBITMQ_URL)
        async with connection:
            channel = await connection.channel()
            main = await channel.declare_queue(NOTIFIER_QUEUE, passive=True)
            dead = await channel.declare_queue(NOTIFIER_DLQ, passive=True)
            main_count = main.declaration_result.message_count
            dead_count = dead.declaration_result.message_count
            assert main_count is not None
            assert dead_count is not None
            return main_count, dead_count

    async def dead_letters(self) -> list[bytes]:
        assert RABBITMQ_URL is not None
        connection = await aio_pika.connect_robust(RABBITMQ_URL)
        async with connection:
            channel = await connection.channel()
            queue = await channel.declare_queue(NOTIFIER_DLQ, passive=True)
            message = await queue.get(fail=False, no_ack=False)
            if message is None:
                return []
            await message.nack(requeue=True)  # only look at it, put it back
            return [message.body]


@pytest_asyncio.fixture
async def env() -> AsyncIterator[Env]:
    assert RABBITMQ_URL is not None
    await delete_queues()
    channel = RecordingChannel("telegram")
    settings = NotifierSettings(  # type: ignore[call-arg]
        _env_file=None,
        rabbitmq_url=SecretStr(RABBITMQ_URL),
        database_url=SecretStr("postgresql+asyncpg://user:password@localhost:5432/db"),
    )
    # the repository is a fake: the real one is tested against PostgreSQL in its own tests
    app = create_app(settings, [channel], InMemorySentNotifications())
    async with RabbitBroker(RABBITMQ_URL) as publisher:
        await app.start()
        try:
            yield Env(app, channel, publisher)
        finally:
            await app.stop()
    await delete_queues()


async def wait_for_dead_letters(env: Env, expected: int) -> None:
    async with asyncio.timeout(5):
        while True:
            if (await env.queue_sizes())[1] == expected:
                return
            await asyncio.sleep(0.05)


async def test_valid_message_reaches_the_channel_and_is_acknowledged(env: Env) -> None:
    await env.publish(make_body())

    await wait_until(lambda: len(env.channel.leads) == 1)
    assert env.channel.leads[0].lead_id == 7
    assert await env.queue_sizes() == (0, 0)  # acknowledged: nothing left, nothing rejected


async def test_message_with_an_unknown_version_goes_to_the_dead_letter_queue(env: Env) -> None:
    original = make_body(version=2)

    await env.publish(original)

    await wait_for_dead_letters(env, 1)
    assert env.channel.leads == []
    assert await env.dead_letters() == [original]  # the letter is kept as it was, for a human


async def test_garbage_goes_to_the_dead_letter_queue(env: Env) -> None:
    await env.publish(b"garbage")

    await wait_for_dead_letters(env, 1)
    assert env.channel.leads == []


async def test_failing_channel_sends_the_message_to_the_dead_letter_queue(env: Env) -> None:
    env.channel.error = RuntimeError("telegram is down")
    original = make_body()

    await env.publish(original)

    await wait_for_dead_letters(env, 1)
    assert len(env.channel.leads) == 1  # tried exactly once: no endless retries
    assert await env.queue_sizes() == (0, 1)
    assert await env.dead_letters() == [original]


async def test_one_bad_message_does_not_stop_the_good_ones(env: Env) -> None:
    await env.publish(b"garbage")
    await env.publish(make_body())

    await wait_until(lambda: len(env.channel.leads) == 1)
    await wait_for_dead_letters(env, 1)


async def test_the_same_event_twice_notifies_once_and_both_are_acknowledged(env: Env) -> None:
    await env.publish(make_body())
    await env.publish(make_body())  # the same event id: the broker may deliver an event twice

    await wait_until(lambda: len(env.channel.leads) == 1)
    await asyncio.sleep(0.5)  # give a wrongly sent second copy time to show up
    assert len(env.channel.leads) == 1
    assert await env.queue_sizes() == (0, 0)  # the duplicate is acknowledged, not rejected
