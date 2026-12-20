from typing import Final

from faststream.rabbit import ExchangeType, RabbitBroker, RabbitExchange, RabbitQueue

EXCHANGE_NAME: Final = "shop.events"
LEAD_CREATED_KEY: Final = "lead.created"
NOTIFIER_QUEUE: Final = "notifier.lead-created"
NOTIFIER_DLQ: Final = "notifier.lead-created.dlq"

EVENTS_EXCHANGE: Final = RabbitExchange(EXCHANGE_NAME, ExchangeType.TOPIC)
NOTIFIER_DEAD_LETTERS: Final = RabbitQueue(NOTIFIER_DLQ, durable=True)
NOTIFIER_QUEUE_DEF: Final = RabbitQueue(
    NOTIFIER_QUEUE,
    durable=True,
    arguments={
        "x-dead-letter-exchange": "",  # "" = the default exchange
        "x-dead-letter-routing-key": NOTIFIER_DLQ,  # default exchange routes by queue name
    },
)


async def declare_topology(broker: RabbitBroker) -> None:
    """Create the exchange, the queues and the binding. Safe to call many times."""
    await broker.connect()
    exchange = await broker.declare_exchange(EVENTS_EXCHANGE)
    await broker.declare_queue(NOTIFIER_DEAD_LETTERS)
    queue = await broker.declare_queue(NOTIFIER_QUEUE_DEF)
    await queue.bind(exchange, LEAD_CREATED_KEY)
