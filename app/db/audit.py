"""DB-backed LLM audit sink and call counter (Spec §11.2 steps 2 and 6).

Each `llm_calls` row is written in its own short session so it persists even if the
request transaction rolls back. Rows hold metadata only (R8).
"""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.repositories import LLMCallRepository


class DBAuditSink:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def __call__(self, **values: Any) -> None:
        async with self._sessionmaker() as db, db.begin():
            await LLMCallRepository.record_call(db, **values)


class DBCallCounter:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def session_calls(self, session_id: uuid.UUID) -> int:
        async with self._sessionmaker() as db:
            return await LLMCallRepository.count_for_session(db, session_id)

    async def calls_today(self) -> int:
        async with self._sessionmaker() as db:
            return await LLMCallRepository.count_today(db)
