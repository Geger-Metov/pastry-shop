"""Fixtures for tests against a real PostgreSQL.

Requires a SEPARATE database whose name ends with `_test`:

    CREATE DATABASE pastry_test;
    TEST_DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@localhost:5432/pastry_test uv run pytest

Without TEST_DATABASE_URL, integration tests are skipped. Tables are recreated at the start
of the session (drop_all + create_all), and each test runs in a transaction that is rolled back.
"""

import os
from collections.abc import AsyncIterator

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import insert, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

import app.infrastructure.persistence.model  # noqa: F401  (registers the models)
from app.core.config import Settings
from app.domain.locale import SUPPORTED_LOCALES
from app.infrastructure.database.base import Base
from app.infrastructure.database.session import get_session
from app.infrastructure.persistence.model.locale import LocaleModel
from app.main import create_app

ORIGIN = "http://localhost:3000"


def _test_database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set: integration tests need a real PostgreSQL")
    database = make_url(url).database or ""
    if not database.endswith("_test"):
        # drop_all wipes ALL tables: guard against running on a real database
        pytest.exit(f"Refusing to run: database {database!r} must end with '_test'", returncode=2)
    return url


@pytest_asyncio.fixture(scope="session")
async def engine() -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(_test_database_url())
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
        # in production the locale lookup table is filled by a migration; here, manually
        await connection.execute(
            insert(LocaleModel), [{"code": code} for code in SUPPORTED_LOCALES]
        )
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Session inside an outer transaction: everything the test does is rolled back."""
    async with engine.connect() as connection:
        transaction = await connection.begin()
        async with AsyncSession(
            bind=connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        ) as session:
            yield session
        await transaction.rollback()


@pytest.fixture
def api_app(session: AsyncSession) -> FastAPI:
    """The application; the database session is the same one the test sees."""
    settings = Settings(
        database_url="postgresql+asyncpg://unused/unused_test",
        shop_currency="RUB",
        phone_default_country_code="996",
        cors_origins=[ORIGIN],
        jwt_secret=SecretStr("test-secret-" + "x" * 32),
    )
    application = create_app(settings)

    async def override_session() -> AsyncIterator[AsyncSession]:
        yield session  # test data is visible to the app, and commit() commits a savepoint

    application.dependency_overrides[get_session] = override_session
    return application


@pytest_asyncio.fixture
async def client(api_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """HTTP client for the app."""
    transport = httpx.ASGITransport(app=api_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
