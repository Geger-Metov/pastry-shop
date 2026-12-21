"""The publisher and the topology against a REAL RabbitMQ.

Set TEST_RABBITMQ_URL (for example amqp://user:password@localhost:5672/) to run them; without it
they are skipped. The tests create the real queues of the shop and purge them before and after.
"""

import asyncio
import json
import os
from collections.abc import AsyncIterator
from dataclasses import dataclass

import aio_pika
import pytest
import pytest_asyncio
from faststream.rabbit import RabbitBroker

from app.outbox.envelope import build_envelope
from app.outbox.rabbitmq import PublishError, RabbitMQPublisher
from app.outbox.topology import (
    EXCHANGE_NAME,
    LEAD_CREATED_KEY,
    NOTIFIER_DEAD_LETTERS,
    NOTIFIER_QUEUE_DEF,
    declare_topology,
)
from tests.helpers import make_outbox_row

RABBITMQ_URL = os.environ.get("TEST_RABBITMQ_URL")

pytestmark = pytest.mark.skipif(RABBITMQ_URL is None, reason="TEST_RABBITMQ_URL is not set")


@dataclass
class Rabbit:
    broker: RabbitBroker
    queue: aio_pika.abc.AbstractQueue
    dead_letters: aio_pika.abc.AbstractQueue


@pytest_asyncio.fixture
async def rabbit() -> AsyncIterator[Rabbit]:
    assert RABBITMQ_URL is not None
    async with RabbitBroker(RABBITMQ_URL) as broker:
        await declare_topology(broker)
        queue = await broker.declare_queue(NOTIFIER_QUEUE_DEF)
        dead_letters = await broker.declare_queue(NOTIFIER_DEAD_LETTERS)
        await queue.purge()
        await dead_letters.purge()
        yield Rabbit(broker, queue, dead_letters)
        await queue.purge()
        await dead_letters.purge()


async def wait_for_message(
    queue: aio_pika.abc.AbstractQueue,
) -> aio_pika.abc.AbstractIncomingMessage:
    """`queue.get` does not wait: it answers at once. RabbitMQ moves dead letters a moment later."""
    async with asyncio.timeout(5):
        while True:
            message = await queue.get(fail=False)
            if message is not None:
                return message
            await asyncio.sleep(0.05)


async def test_declaring_the_topology_twice_is_allowed(rabbit: Rabbit) -> None:
    await declare_topology(rabbit.broker)  # idempotent: the same settings, no error


async def test_published_event_reaches_the_queue_as_a_persistent_json_message(
    rabbit: Rabbit,
) -> None:
    row = make_outbox_row()

    await RabbitMQPublisher(rabbit.broker).publish(row)

    message = await rabbit.queue.get(timeout=5)
    assert json.loads(message.body) == build_envelope(row)
    assert message.delivery_mode == aio_pika.DeliveryMode.PERSISTENT
    assert message.content_type == "application/json"
    assert message.message_id == str(row.id)
    assert message.correlation_id == str(row.correlation_id)
    assert message.routing_key == LEAD_CREATED_KEY
    assert message.exchange == EXCHANGE_NAME
    await message.ack()


async def test_event_without_correlation_id_is_published(rabbit: Rabbit) -> None:
    await RabbitMQPublisher(rabbit.broker).publish(make_outbox_row(correlation_id=None))

    message = await rabbit.queue.get(timeout=5)
    # consumers read the correlation id from the body: FastStream fills the AMQP property with
    # a generated value when we pass None, so the property is not checked here
    assert json.loads(message.body)["correlation_id"] is None
    await message.ack()


async def test_message_with_no_matching_queue_makes_publish_fail(rabbit: Rabbit) -> None:
    # nobody is bound to "lead.deleted": RabbitMQ would drop the message silently, but the
    # relay must NOT mark the row as published, so publish() has to raise
    with pytest.raises(PublishError, match="NO_ROUTE"):
        await RabbitMQPublisher(rabbit.broker).publish(make_outbox_row(type="lead.deleted"))


async def test_rejected_message_goes_to_the_dead_letter_queue(rabbit: Rabbit) -> None:
    row = make_outbox_row()
    await RabbitMQPublisher(rabbit.broker).publish(row)

    message = await rabbit.queue.get(timeout=5)
    await message.reject(requeue=False)  # what the consumer does with a poison message

    dead = await wait_for_message(rabbit.dead_letters)
    assert json.loads(dead.body) == build_envelope(row)
    await dead.ack()
    assert (await rabbit.queue.get(fail=False)) is None
