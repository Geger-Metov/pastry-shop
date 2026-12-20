from faststream.rabbit import RabbitBroker

from app.infrastructure.persistence.model.outbox import OutboxEventModel
from app.outbox.envelope import encode_envelope
from app.outbox.topology import EVENTS_EXCHANGE

PUBLISH_TIMEOUT_SECONDS = 10.0


class RabbitMQPublisher:
    def __init__(self, broker: RabbitBroker) -> None:
        self._broker = broker

    async def publish(self, row: OutboxEventModel) -> None:
        await self._broker.publish(
            encode_envelope(row),
            exchange=EVENTS_EXCHANGE,
            routing_key=row.type,
            persist=True,
            mandatory=True,
            content_type="application/json",
            message_id=str(row.id),
            correlation_id=None if row.correlation_id is None else str(row.correlation_id),
            timeout=PUBLISH_TIMEOUT_SECONDS,
        )
