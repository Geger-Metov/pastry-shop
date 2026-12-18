from collections.abc import Awaitable, Callable
from uuid import UUID, uuid4

from fastapi import Request, Response

HEADER = "X-Request-ID"


def parse_correlation_id(value: str | None) -> UUID:
    """The id from the header if it is a valid UUID, otherwise a new one.

    The header comes from the client, so it is never trusted: a UUID is safe to store and log.
    """
    if value is not None:
        try:
            return UUID(value)
        except ValueError:
            pass
    return uuid4()


async def correlation_id_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    correlation_id = parse_correlation_id(request.headers.get(HEADER))
    request.state.correlation_id = correlation_id
    response = await call_next(request)
    response.headers[HEADER] = str(correlation_id)
    return response
