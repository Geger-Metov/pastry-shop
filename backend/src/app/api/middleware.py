from collections.abc import Awaitable, Callable
from uuid import UUID, uuid4

from fastapi import Request, Response

HEADER = "X-Request-ID"


def parse_correlation_id(value: str | None) -> UUID:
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
    request.state.correlation_id = correlation_id  # (1) available to the rest of the request
    response = await call_next(request)  # (2) the endpoint runs here
    response.headers[HEADER] = str(correlation_id)  # (3) send the id back to the client
    return response
