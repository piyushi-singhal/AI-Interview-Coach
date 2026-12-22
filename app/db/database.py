"""Async engine and session-factory construction (one engine per process)."""

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings


def create_engine(url: str | None = None, **kwargs: object) -> AsyncEngine:
    options: dict[str, object] = {"pool_size": settings.DB_POOL_SIZE, "max_overflow": 5}
    options.update(kwargs)
    return create_async_engine(url or settings.DATABASE_URL, **options)


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
