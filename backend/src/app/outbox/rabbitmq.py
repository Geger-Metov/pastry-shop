import logging

from aiormq.abc import DeliveredMessage
from faststream.rabbit import RabbitBroker
from pamqp.commands import Basic

from app.infrastructure.persistence.model.outbox import OutboxEventModel
from app.outbox.envelope import encode_envelope
from app.outbox.topology import EVENTS_EXCHANGE

logger = logging.getLogger(__name__)

PUBLISH_TIMEOUT_SECONDS = 10.0


class PublishError(Exception):
    """The broker did not confirm the message. The relay keeps the row and tries again later."""


class RabbitMQPublisher:
    def __init__(self, broker: RabbitBroker) -> None:
        self._broker = broker

    async def publish(self, row: OutboxEventModel) -> None:
        confirmation = await self._broker.publish(
            encode_envelope(row),
            exchange=EVENTS_EXCHANGE,
            routing_key=row.type,
            persist=True,
            mandatory=True,  # ask the broker to return the message if no queue matches
            content_type="application/json",
            message_id=str(row.id),
            correlation_id=None if row.correlation_id is None else str(row.correlation_id),
            timeout=PUBLISH_TIMEOUT_SECONDS,
        )
        # Checked on a real broker: for an unroutable message publish() does NOT raise. It
        # returns the "Basic.Return" instead of the "Basic.Ack", so we must look at it here.
        if not isinstance(confirmation, Basic.Ack):
            if isinstance(confirmation, DeliveredMessage) and isinstance(
                confirmation.delivery, Basic.Return
            ):
                reason = f"returned: {confirmation.delivery.reply_text}"
            else:
                reason = type(confirmation).__name__
            raise PublishError(f"{row.type} {row.id} was not confirmed by the broker ({reason})")
        logger.info("published %s %s", row.type, row.id)  # never the payload: personal data
