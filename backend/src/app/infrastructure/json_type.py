"""The JSON type shared by event payloads and JSONB columns."""

# Exactly what JSON can hold, nested without limit. Decimal, date and datetime are NOT in it:
# they must be converted to strings before they go into a payload.
type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None
