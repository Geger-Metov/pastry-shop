"""The consumer: reads the queue notifier.lead-created and gives every event to the handler."""

from faststream import FastStream
from faststream.middlewares import AckPolicy
from faststream.rabbit import RabbitBroker, RabbitMessage

from notifier.core.config import NotifierSettings
from notifier.events import EventEnvelope
from notifier.handler import NotifyLeadCreated
from notifier.infrastructure.database.session import create_engine, create_sessionmaker
from notifier.infrastructure.persistence.repositories.sent_notification_repo import (
    SentNotificationRepository,
    SqlSentNotificationRepository,
)
from notifier.notification.port import Channel
from notifier.topology import EVENTS_EXCHANGE, NOTIFIER_DEAD_LETTERS, NOTIFIER_QUEUE_DEF


def create_app(
    settings: NotifierSettings,
    channels: list[Channel],
    repository: SentNotificationRepository | None = None,
) -> FastStream:
    broker = RabbitBroker(settings.rabbitmq_url.get_secret_value())
    app = FastStream(broker)

    if repository is None:
        engine = create_engine(settings.database_url.get_secret_value())
        sessions = create_sessionmaker(engine)
        repository = SqlSentNotificationRepository(sessions)

        @app.after_shutdown
        async def stop_engine() -> None:
            await engine.dispose()

    handler = NotifyLeadCreated(channels, repository)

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
