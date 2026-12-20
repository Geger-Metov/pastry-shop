import json

from app.infrastructure.json_type import JsonValue
from app.infrastructure.persistence.model.outbox import OutboxEventModel


def build_envelope(row: OutboxEventModel) -> dict[str, JsonValue]:
    return {
        "id": str(row.id),
        "type": row.type,
        "version": row.version,
        "occurred_at": row.occurred_at.isoformat(),
        "correlation_id": None if row.correlation_id is None else str(row.correlation_id),
        "data": row.payload,
    }


def encode_envelope(row: OutboxEventModel) -> bytes:
    return json.dumps(build_envelope(row), separators=(",", ":")).encode()
