"""The names and settings of the exchange and the queues. The relay declares the same ones.

If the two programs describe a queue differently, RabbitMQ refuses the second declaration
(PRECONDITION_FAILED), so keep this file identical to backend/src/app/outbox/topology.py.
"""

from typing import Final

from faststream.rabbit import ExchangeType, RabbitExchange, RabbitQueue

EXCHANGE_NAME: Final = "shop.events"
LEAD_CREATED_KEY: Final = "lead.created"
NOTIFIER_QUEUE: Final = "notifier.lead-created"
NOTIFIER_DLQ: Final = "notifier.lead-created.dlq"

EVENTS_EXCHANGE: Final = RabbitExchange(EXCHANGE_NAME, ExchangeType.TOPIC, durable=True)
NOTIFIER_DEAD_LETTERS: Final = RabbitQueue(NOTIFIER_DLQ, durable=True)
NOTIFIER_QUEUE_DEF: Final = RabbitQueue(
    NOTIFIER_QUEUE,
    durable=True,
    routing_key=LEAD_CREATED_KEY,  # the binding: only lead.created letters come to this queue
    arguments={
        "x-dead-letter-exchange": "",  # "" = the default exchange
        "x-dead-letter-routing-key": NOTIFIER_DLQ,  # default exchange routes by queue name
    },
)
