from faststream.rabbit import RabbitBroker

from app.core.config import get_broker_settings
from app.infrastructure.persistence.model.outbox import OutboxEventModel
from app.outbox.envelope import encode_envelope


class RabbitMQPublisher:
    def __init__(self) -> None:
        pass

    async def publish(self, row: OutboxEventModel) -> None:
        broker_settings = get_broker_settings()
        broker = RabbitBroker(broker_settings.rabbitmq_url.get_secret_value())
        envelope = encode_envelope(row)
        await broker.publish(envelope, persist=True)
