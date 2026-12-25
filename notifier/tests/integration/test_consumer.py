"""The consumer against a REAL RabbitMQ.

Set TEST_RABBITMQ_URL (for example amqp://user:password@localhost:5672/) to run them; without it
they are skipped. The tests DELETE the real queues notifier.lead-created and its dead-letter
queue, so never point them at a broker that holds real events.
"""

import asyncio
import copy
import json
import os
from collections.abc import AsyncIterator, Callable
from typing import Any

import aio_pika
import pytest
import pytest_asyncio
from faststream import FastStream
from faststream.rabbit import RabbitBroker
from pydantic import SecretStr

from notifier.app import create_app
from notifier.core.config import NotifierSettings
from notifier.events import LeadCreatedData
from notifier.topology import (
    EVENTS_EXCHANGE,
    LEAD_CREATED_KEY,
    NOTIFIER_DLQ,
    NOTIFIER_QUEUE,
)

RABBITMQ_URL = os.environ.get("TEST_RABBITMQ_URL")

pytestmark = pytest.mark.skipif(RABBITMQ_URL is None, reason="TEST_RABBITMQ_URL is not set")

EXAMPLE: dict[str, Any] = {
    "id": "0f6c9a52-4bde-4a7e-9c1f-3b1f3f2a9d10",
    "type": "lead.created",
    "version": 1,
    "occurred_at": "2026-12-09T14:21:05.123456Z",
    "correlation_id": None,
    "data": {
        "lead_id": 7,
        "name": "Анна",
        "phone": "+996555123456",
        "email": None,
        "desired_date": None,
        "servings": None,
        "budget": None,
        "decor": None,
        "comment": None,
        "design_description": None,
    },
}


class RecordingNotifier:
    name = "test"

    def __init__(self) -> None:
        self.leads: list[LeadCreatedData] = []
        self.error: Exception | None = None

    async def notify(self, lead: LeadCreatedData) -> None:
        self.leads.append(lead)
        if self.error is not None:
            raise self.error


def body(**changes: Any) -> bytes:
    return json.dumps({**copy.deepcopy(EXAMPLE), **changes}).encode()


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
    def __init__(self, app: FastStream, notifier: RecordingNotifier, publisher: RabbitBroker):
        self.app = app
        self.notifier = notifier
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
    notifier = RecordingNotifier()
    settings = NotifierSettings(  # type: ignore[call-arg]
        _env_file=None,
        rabbitmq_url=SecretStr(RABBITMQ_URL),
        database_url=SecretStr("postgresql+asyncpg://user:password@localhost:5432/db"),
    )
    app = create_app(settings, notifier)
    async with RabbitBroker(RABBITMQ_URL) as publisher:
        await app.start()
        try:
            yield Env(app, notifier, publisher)
        finally:
            await app.stop()
    await delete_queues()


async def wait_for_dead_letters(env: Env, expected: int) -> None:
    async with asyncio.timeout(5):
        while True:
            if (await env.queue_sizes())[1] == expected:
                return
            await asyncio.sleep(0.05)


async def test_valid_message_reaches_the_notifier_and_is_acknowledged(env: Env) -> None:
    await env.publish(body())

    await wait_until(lambda: len(env.notifier.leads) == 1)
    assert env.notifier.leads[0].lead_id == 7
    assert await env.queue_sizes() == (0, 0)  # acknowledged: nothing left, nothing rejected


async def test_message_with_an_unknown_version_goes_to_the_dead_letter_queue(env: Env) -> None:
    original = body(version=2)

    await env.publish(original)

    await wait_for_dead_letters(env, 1)
    assert env.notifier.leads == []
    assert await env.dead_letters() == [original]  # the letter is kept as it was, for a human


async def test_garbage_goes_to_the_dead_letter_queue(env: Env) -> None:
    await env.publish(b"garbage")

    await wait_for_dead_letters(env, 1)
    assert env.notifier.leads == []


async def test_failing_notifier_sends_the_message_to_the_dead_letter_queue(env: Env) -> None:
    env.notifier.error = RuntimeError("telegram is down")
    original = body()

    await env.publish(original)

    await wait_for_dead_letters(env, 1)
    assert len(env.notifier.leads) == 1  # tried exactly once: no endless retries
    assert await env.queue_sizes() == (0, 1)
    assert await env.dead_letters() == [original]


async def test_one_bad_message_does_not_stop_the_good_ones(env: Env) -> None:
    await env.publish(b"garbage")
    await env.publish(body())

    await wait_until(lambda: len(env.notifier.leads) == 1)
    await wait_for_dead_letters(env, 1)
