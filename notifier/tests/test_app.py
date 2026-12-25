"""The consumer with FastStream's in-memory broker: no RabbitMQ needed.

The in-memory broker raises the error of the handler in `publish`. A real broker does not:
it rejects the message (tests/integration/test_consumer.py checks that).
"""

import copy
import json
from typing import Any

import pytest
from faststream import FastStream
from faststream.rabbit import RabbitBroker, TestRabbitBroker
from pydantic import SecretStr, ValidationError

from notifier.app import create_app
from notifier.core.config import NotifierSettings
from notifier.events import LeadCreatedData
from notifier.topology import EVENTS_EXCHANGE, LEAD_CREATED_KEY, NOTIFIER_QUEUE_DEF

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

    def __init__(self, error: Exception | None = None) -> None:
        self.leads: list[LeadCreatedData] = []
        self._error = error

    async def notify(self, lead: LeadCreatedData) -> None:
        self.leads.append(lead)
        if self._error is not None:
            raise self._error


def make_app(notifier: RecordingNotifier) -> FastStream:
    settings = NotifierSettings(  # type: ignore[call-arg]
        _env_file=None,
        rabbitmq_url=SecretStr("amqp://user:password@localhost:5672/"),
        database_url=SecretStr("postgresql+asyncpg://user:password@localhost:5432/db"),
    )
    return create_app(settings, notifier)


async def send(app: FastStream, body: bytes) -> None:
    assert isinstance(app.broker, RabbitBroker)
    async with TestRabbitBroker(app.broker, connect_only=False) as broker:
        await broker.publish(
            body, queue=NOTIFIER_QUEUE_DEF, exchange=EVENTS_EXCHANGE, routing_key=LEAD_CREATED_KEY
        )


def body(**changes: Any) -> bytes:
    return json.dumps({**copy.deepcopy(EXAMPLE), **changes}).encode()


async def test_valid_message_reaches_the_notifier() -> None:
    notifier = RecordingNotifier()

    await send(make_app(notifier), body())

    assert [lead.lead_id for lead in notifier.leads] == [7]
    assert notifier.leads[0].name == "Анна"


async def test_message_with_an_unknown_version_is_not_given_to_the_notifier() -> None:
    notifier = RecordingNotifier()

    with pytest.raises(ValidationError):
        await send(make_app(notifier), body(version=2))

    assert notifier.leads == []


async def test_garbage_is_not_given_to_the_notifier() -> None:
    notifier = RecordingNotifier()

    with pytest.raises(ValidationError):
        await send(make_app(notifier), b"garbage")

    assert notifier.leads == []


async def test_error_of_the_notifier_is_not_hidden() -> None:
    # if it were swallowed, the message would be acknowledged and the notification lost
    notifier = RecordingNotifier(error=RuntimeError("telegram is down"))

    with pytest.raises(RuntimeError, match="telegram is down"):
        await send(make_app(notifier), body())


async def test_validation_error_does_not_repeat_personal_data() -> None:
    data = {**EXAMPLE["data"], "name": "Анна-Секретная", "phone": "+996555000111", "budget": "12,5"}

    with pytest.raises(ValidationError) as error:
        await send(make_app(RecordingNotifier()), body(data=data))

    assert "Секретная" not in str(error.value)
    assert "+996555000111" not in str(error.value)
    assert "12,5" not in str(error.value)
