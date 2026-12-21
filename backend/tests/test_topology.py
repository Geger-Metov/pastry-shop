"""The topology is declared in the right order, with the documented names and arguments."""

from typing import Any, cast

from faststream.rabbit import ExchangeType, RabbitBroker, RabbitExchange, RabbitQueue

from app.outbox.topology import (
    EVENTS_EXCHANGE,
    EXCHANGE_NAME,
    LEAD_CREATED_KEY,
    NOTIFIER_DEAD_LETTERS,
    NOTIFIER_DLQ,
    NOTIFIER_QUEUE,
    NOTIFIER_QUEUE_DEF,
    declare_topology,
)


class FakeQueue:
    def __init__(self, calls: list[tuple[str, Any]]) -> None:
        self._calls = calls

    async def bind(self, exchange: object, routing_key: str) -> None:
        self._calls.append(("bind", routing_key))


class FakeBroker:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def connect(self) -> None:
        self.calls.append(("connect", None))

    async def declare_exchange(self, exchange: RabbitExchange) -> str:
        self.calls.append(("exchange", exchange.name))
        return "exchange-object"

    async def declare_queue(self, queue: RabbitQueue) -> FakeQueue:
        self.calls.append(("queue", queue.name))
        return FakeQueue(self.calls)


async def test_declares_everything_once_and_binds_the_main_queue() -> None:
    broker = FakeBroker()

    await declare_topology(cast("RabbitBroker", broker))

    assert broker.calls == [
        ("connect", None),
        ("exchange", EXCHANGE_NAME),
        ("queue", NOTIFIER_DLQ),  # both queues must exist: the dead-letter queue is not optional
        ("queue", NOTIFIER_QUEUE),
        ("bind", LEAD_CREATED_KEY),
    ]


def test_names_match_the_documentation() -> None:
    # docs/architecture/events.md: <service>.<event>, and <queue>.dlq for the dead letters
    assert EXCHANGE_NAME == "shop.events"
    assert LEAD_CREATED_KEY == "lead.created"
    assert NOTIFIER_QUEUE == "notifier.lead-created"
    assert NOTIFIER_DLQ == "notifier.lead-created.dlq"


def test_exchange_is_a_durable_topic_exchange() -> None:
    assert EVENTS_EXCHANGE.type is ExchangeType.TOPIC
    assert EVENTS_EXCHANGE.durable is True


def test_both_queues_are_durable() -> None:
    assert NOTIFIER_QUEUE_DEF.durable is True
    assert NOTIFIER_DEAD_LETTERS.durable is True


def test_main_queue_sends_rejected_messages_to_the_dead_letter_queue() -> None:
    arguments = NOTIFIER_QUEUE_DEF.arguments or {}

    # "" is the default exchange: it routes by queue name, so the key is the DLQ name
    assert arguments["x-dead-letter-exchange"] == ""
    assert arguments["x-dead-letter-routing-key"] == NOTIFIER_DLQ
