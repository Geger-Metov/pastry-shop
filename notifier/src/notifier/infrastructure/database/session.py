from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from notifier.core.config import get_settings


def create_engine(database_url: str) -> AsyncEngine:
    """Engine for the given URL. The connection is opened lazily, on first use."""
    return create_async_engine(database_url, pool_pre_ping=True)


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@lru_cache
def get_engine() -> AsyncEngine:
    # Created lazily so that importing the module does not require DATABASE_URL (tests, Alembic)
    return create_engine(get_settings().database_url.get_secret_value())


@lru_cache
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    return create_sessionmaker(get_engine())
