"""The names the notifier and the relay must agree on (docs/architecture/events.md)."""

from faststream.rabbit import ExchangeType

from notifier.topology import (
    EVENTS_EXCHANGE,
    EXCHANGE_NAME,
    LEAD_CREATED_KEY,
    NOTIFIER_DEAD_LETTERS,
    NOTIFIER_DLQ,
    NOTIFIER_QUEUE,
    NOTIFIER_QUEUE_DEF,
)


def test_names_match_the_documentation() -> None:
    # the dead-letter queue is a different queue, named after the main one
    assert EXCHANGE_NAME == "shop.events"
    assert LEAD_CREATED_KEY == "lead.created"
    assert NOTIFIER_QUEUE == "notifier.lead-created"
    assert NOTIFIER_DLQ == "notifier.lead-created.dlq"


def test_exchange_is_a_durable_topic_exchange() -> None:
    assert EVENTS_EXCHANGE.name == EXCHANGE_NAME
    assert EVENTS_EXCHANGE.type is ExchangeType.TOPIC
    assert EVENTS_EXCHANGE.durable is True


def test_both_queues_are_durable() -> None:
    assert NOTIFIER_QUEUE_DEF.durable is True
    assert NOTIFIER_DEAD_LETTERS.durable is True


def test_main_queue_is_bound_to_lead_created_only() -> None:
    # without the routing key FastStream would create the queue but nothing would reach it
    assert NOTIFIER_QUEUE_DEF.routing_key == LEAD_CREATED_KEY


def test_main_queue_sends_rejected_messages_to_the_dead_letter_queue() -> None:
    arguments = NOTIFIER_QUEUE_DEF.arguments or {}

    # "" is the default exchange: it routes by queue name, so the key is the DLQ name
    assert arguments["x-dead-letter-exchange"] == ""
    assert arguments["x-dead-letter-routing-key"] == NOTIFIER_DLQ
