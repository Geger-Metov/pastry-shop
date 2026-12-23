"""The consumer: reads the queue notifier.lead-created and gives every event to the handler."""

from faststream import FastStream
from faststream.middlewares import AckPolicy
from faststream.rabbit import RabbitBroker, RabbitMessage

from notifier.core.config import NotifierSettings
from notifier.events import EventEnvelope
from notifier.handler import NotifyLeadCreated
from notifier.notification.port import LeadNotifier
from notifier.topology import EVENTS_EXCHANGE, NOTIFIER_DEAD_LETTERS, NOTIFIER_QUEUE_DEF


def create_app(settings: NotifierSettings, notifier: LeadNotifier) -> FastStream:
    broker = RabbitBroker(settings.rabbitmq_url.get_secret_value())
    app = FastStream(broker)
    handler = NotifyLeadCreated(notifier)

    # Giving the queue AND the exchange makes FastStream create both and bind them.
    # REJECT_ON_ERROR: a letter that fails is rejected, and RabbitMQ moves it to the
    # dead-letter queue. It is neither lost nor retried forever.
    @broker.subscriber(NOTIFIER_QUEUE_DEF, EVENTS_EXCHANGE, ack_policy=AckPolicy.REJECT_ON_ERROR)
    async def on_lead_created(message: RabbitMessage) -> None:
        # The raw text is checked here and not by FastStream, so that an error
        # never repeats the data of a lead (names, phones) in the log.
        envelope = EventEnvelope.model_validate_json(message.body)
        await handler.handle(envelope)

    @app.after_startup
    async def declare_dead_letter_queue() -> None:
        # FastStream creates the main queue, but not the queue for the rejected letters
        await broker.declare_queue(NOTIFIER_DEAD_LETTERS)

    return app
