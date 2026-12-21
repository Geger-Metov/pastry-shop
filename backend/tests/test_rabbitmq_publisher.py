"""The publisher with a fake broker: what it sends, and how it reads the broker's answer.

The real broker is covered by tests/integration/test_rabbitmq.py.
"""

import json
import logging
from typing import TYPE_CHECKING, Any, cast

import pytest
from aiormq.abc import DeliveredMessage
from pamqp.commands import Basic
from pamqp.header import ContentHeader

from app.outbox.envelope import build_envelope
from app.outbox.rabbitmq import PublishError, RabbitMQPublisher
from app.outbox.topology import EVENTS_EXCHANGE
from tests.helpers import make_outbox_row

if TYPE_CHECKING:
    from faststream.rabbit import RabbitBroker


def returned_message() -> DeliveredMessage:
    """What a real broker gives back when no queue matches a `mandatory` message."""
    returned = Basic.Return(312, "NO_ROUTE", "shop.events", "lead.deleted")
    return DeliveredMessage(returned, ContentHeader(), b"", cast("Any", None))


class FakeBroker:
    def __init__(self, answer: object = None) -> None:
        self.answer: object = Basic.Ack() if answer is None else answer
        self.calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    async def publish(self, *args: Any, **kwargs: Any) -> object:
        self.calls.append((args, kwargs))
        return self.answer


def publisher_for(broker: FakeBroker) -> RabbitMQPublisher:
    return RabbitMQPublisher(cast("RabbitBroker", broker))


async def test_publishes_the_envelope_to_the_events_exchange() -> None:
    broker = FakeBroker()
    row = make_outbox_row()

    await publisher_for(broker).publish(row)

    ((args, kwargs),) = broker.calls
    assert json.loads(args[0]) == build_envelope(row)
    assert kwargs["exchange"] is EVENTS_EXCHANGE
    assert kwargs["routing_key"] == "lead.created"  # the routing key is the event type


async def test_message_is_persistent_json_with_ids() -> None:
    broker = FakeBroker()
    row = make_outbox_row()

    await publisher_for(broker).publish(row)

    (_, kwargs) = broker.calls[0]
    assert kwargs["persist"] is True
    assert kwargs["mandatory"] is True
    assert kwargs["content_type"] == "application/json"
    assert kwargs["message_id"] == str(row.id)
    assert kwargs["correlation_id"] == str(row.correlation_id)
    assert kwargs["timeout"] > 0  # never wait for the broker forever


async def test_missing_correlation_id_is_not_sent_as_the_text_none() -> None:
    broker = FakeBroker()

    await publisher_for(broker).publish(make_outbox_row(correlation_id=None))

    (_, kwargs) = broker.calls[0]
    assert kwargs["correlation_id"] is None


async def test_returned_message_raises_so_the_row_stays_unsent() -> None:
    broker = FakeBroker(returned_message())

    with pytest.raises(PublishError, match="NO_ROUTE"):
        await publisher_for(broker).publish(make_outbox_row(type="lead.deleted"))


@pytest.mark.parametrize("answer", [Basic.Nack(), Basic.Reject(1)])
async def test_negative_answer_raises(answer: object) -> None:
    with pytest.raises(PublishError):
        await publisher_for(FakeBroker(answer)).publish(make_outbox_row())


async def test_broker_errors_are_not_hidden() -> None:
    class DownBroker(FakeBroker):
        async def publish(self, *args: Any, **kwargs: Any) -> object:
            raise ConnectionError("broker is down")

    with pytest.raises(ConnectionError):
        await publisher_for(DownBroker()).publish(make_outbox_row())


async def test_error_message_has_type_and_id_but_no_personal_data() -> None:
    broker = FakeBroker(returned_message())

    with pytest.raises(PublishError) as error:
        await publisher_for(broker).publish(make_outbox_row())

    text = str(error.value)
    assert "lead.created" in text
    assert "0f6c9a52-4bde-4a7e-9c1f-3b1f3f2a9d10" in text
    assert "Анна" not in text
    assert "+996555123456" not in text


async def test_success_is_logged_without_the_payload(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)

    await publisher_for(FakeBroker()).publish(make_outbox_row())

    assert "published lead.created 0f6c9a52-4bde-4a7e-9c1f-3b1f3f2a9d10" in caplog.text
    assert "Анна" not in caplog.text
    assert "+996555123456" not in caplog.text
