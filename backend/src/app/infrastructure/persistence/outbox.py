from uuid import UUID

from app.domain.event import DomainEvent
from app.infrastructure.events.serialization import serialize
from app.infrastructure.persistence.model.outbox import OutboxEventModel


def to_outbox_event(event: DomainEvent, correlation_id: UUID | None) -> OutboxEventModel:
    type, version, payload = serialize(event)
    return OutboxEventModel(type=type, version=version, payload=payload)
