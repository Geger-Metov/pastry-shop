from uuid import UUID, uuid4

import httpx
from fastapi import FastAPI

from app.api.middleware import HEADER, correlation_id_middleware, parse_correlation_id


def test_valid_uuid_is_kept() -> None:
    value = uuid4()

    assert parse_correlation_id(str(value)) == value


def test_missing_header_gives_a_new_uuid() -> None:
    assert isinstance(parse_correlation_id(None), UUID)


def test_invalid_header_is_replaced_not_trusted() -> None:
    result = parse_correlation_id("'; DROP TABLE lead; --")

    assert isinstance(result, UUID)


def make_app() -> FastAPI:
    app = FastAPI()
    app.middleware("http")(correlation_id_middleware)

    @app.get("/ping")
    async def ping() -> None:
        return None

    return app


async def test_response_has_the_header_of_the_request() -> None:
    value = uuid4()
    transport = httpx.ASGITransport(app=make_app())

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/ping", headers={HEADER: str(value)})

    assert response.headers[HEADER] == str(value)


async def test_response_gets_a_new_header_if_the_request_has_none() -> None:
    transport = httpx.ASGITransport(app=make_app())

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/ping")

    UUID(response.headers[HEADER])  # a valid UUID, otherwise this raises
