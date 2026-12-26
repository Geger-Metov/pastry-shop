"""The consumer with FastStream's in-memory broker: no RabbitMQ needed.

The in-memory broker raises the error of the handler in `publish`. A real broker does not:
it rejects the message (tests/integration/test_consumer.py checks that).
"""

import pytest
from faststream import FastStream
from faststream.rabbit import RabbitBroker, TestRabbitBroker
from pydantic import SecretStr, ValidationError

from notifier.app import create_app
from notifier.core.config import NotifierSettings
from notifier.notification.errors import DeliveryFailedError
from notifier.topology import EVENTS_EXCHANGE, LEAD_CREATED_KEY, NOTIFIER_QUEUE_DEF
from tests.fakes import InMemorySentNotifications, RecordingChannel
from tests.helpers import EXAMPLE, make_body


def make_app(
    channel: RecordingChannel, repository: InMemorySentNotifications | None = None
) -> FastStream:
    settings = NotifierSettings(  # type: ignore[call-arg]
        _env_file=None,
        rabbitmq_url=SecretStr("amqp://user:password@localhost:5672/"),
        database_url=SecretStr("postgresql+asyncpg://user:password@localhost:5432/db"),
    )
    # a fake repository: these tests need neither a broker nor a database
    return create_app(settings, [channel], repository or InMemorySentNotifications())


async def send(app: FastStream, *bodies: bytes) -> None:
    assert isinstance(app.broker, RabbitBroker)
    async with TestRabbitBroker(app.broker, connect_only=False) as broker:
        for body in bodies:
            await broker.publish(
                body,
                queue=NOTIFIER_QUEUE_DEF,
                exchange=EVENTS_EXCHANGE,
                routing_key=LEAD_CREATED_KEY,
            )


async def test_valid_message_reaches_the_channel() -> None:
    channel = RecordingChannel()

    await send(make_app(channel), make_body())

    assert [lead.lead_id for lead in channel.leads] == [7]
    assert channel.leads[0].name == "Анна"


async def test_message_with_an_unknown_version_is_not_given_to_the_channel() -> None:
    channel = RecordingChannel()

    with pytest.raises(ValidationError):
        await send(make_app(channel), make_body(version=2))

    assert channel.leads == []


async def test_garbage_is_not_given_to_the_channel() -> None:
    channel = RecordingChannel()

    with pytest.raises(ValidationError):
        await send(make_app(channel), b"garbage")

    assert channel.leads == []


async def test_a_failing_channel_is_not_hidden() -> None:
    # if the error were swallowed, the message would be acknowledged and the notification lost
    channel = RecordingChannel("telegram", error=RuntimeError("telegram is down"))

    with pytest.raises(DeliveryFailedError, match="telegram"):
        await send(make_app(channel), make_body())


async def test_the_same_event_twice_notifies_once() -> None:
    channel = RecordingChannel()

    await send(make_app(channel), make_body(), make_body())

    assert len(channel.leads) == 1


async def test_validation_error_does_not_repeat_personal_data() -> None:
    data = {**EXAMPLE["data"], "name": "Анна-Секретная", "phone": "+996555000111", "budget": "12,5"}

    with pytest.raises(ValidationError) as error:
        await send(make_app(RecordingChannel()), make_body(data=data))

    assert "Секретная" not in str(error.value)
    assert "+996555000111" not in str(error.value)
    assert "12,5" not in str(error.value)
