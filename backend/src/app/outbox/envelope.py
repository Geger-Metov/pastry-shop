import json
from datetime import UTC, datetime

from app.infrastructure.json_type import JsonValue
from app.infrastructure.persistence.model.outbox import OutboxEventModel


def _utc_iso(moment: datetime) -> str:
    """ISO 8601 in UTC with the `Z` suffix, as in docs/architecture/events.md."""
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def build_envelope(row: OutboxEventModel) -> dict[str, JsonValue]:
    return {
        "id": str(row.id),
        "type": row.type,
        "version": row.version,
        "occurred_at": _utc_iso(row.occurred_at),
        "correlation_id": None if row.correlation_id is None else str(row.correlation_id),
        "data": row.payload,
    }


def encode_envelope(row: OutboxEventModel) -> bytes:
    return json.dumps(build_envelope(row), separators=(",", ":")).encode()
