"""Shared fixtures. Tests run against a real PostgreSQL 16 (Spec §18.1) and FakeLLMProvider (R2).

Set TEST_DATABASE_URL (default: postgresql+asyncpg://coach:coach@localhost:5432/coach_test).
The schema is migrated once per test session; tables are truncated before each test.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

TEST_DB = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://coach:coach@localhost:5432/coach_test"
)
os.environ["DATABASE_URL"] = TEST_DB
os.environ["LLM_DEFAULT_PROVIDER"] = "fake"
os.environ["APP_ENV"] = "test"
os.environ.setdefault("JWT_SECRET", "test-secret-that-is-at-least-32-characters-long")

import httpx  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool  # noqa: E402

from app.api.deps import Container, limiter  # noqa: E402
from app.core.enums import Provider  # noqa: E402
from app.core.llm_gateway import FakeLLMProvider, LLMGateway  # noqa: E402
from app.db.audit import DBAuditSink, DBCallCounter  # noqa: E402
from app.main import build_container, create_app  # noqa: E402
from app.prompts.registry import PromptRegistry  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

TABLES = (
    "evaluation_run_cases, evaluation_runs, llm_calls, reports, evaluations, turns, "
    "questions, role_profiles, sessions, users, prompt_versions"
)

STRONG_ANSWER = (
    "I built a payments service in Python with FastAPI and Postgres and personally owned the retry "
    "logic and idempotency keys. We verified it with load tests at two thousand requests per second "
    "and found no duplicate charges over a week of canary traffic, then rolled it out to all users "
    "after reviewing the error budget with the on-call team and documenting the rollback plan."
)
MEDIUM_ANSWER = (
    "I would start by reproducing the issue locally, then check the logs and recent deploys "
    "to narrow down which change caused it before fixing it."
)


@pytest.fixture(scope="session", autouse=True)
def _migrated_database() -> None:
    env = {**os.environ, "DATABASE_URL": TEST_DB}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        pytest.exit(
            "Could not migrate the test database. Start PostgreSQL (e.g. `docker compose -f "
            "docker/docker-compose.yml up -d db`) and create database 'coach_test', or set "
            f"TEST_DATABASE_URL.\n{result.stderr[-2000:]}",
            returncode=2,
        )


@pytest.fixture
async def sm() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(TEST_DB, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))
    yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    await engine.dispose()


@pytest.fixture
async def registry(sm: async_sessionmaker[AsyncSession]) -> PromptRegistry:
    reg = PromptRegistry()
    reg.load()
    async with sm() as db, db.begin():
        await reg.sync_to_db(db)
    return reg


@pytest.fixture
def fake() -> FakeLLMProvider:
    return FakeLLMProvider()


@pytest.fixture
def gateway(fake: FakeLLMProvider, sm: async_sessionmaker[AsyncSession]) -> LLMGateway:
    return LLMGateway(
        providers={Provider.FAKE: fake},
        audit_sink=DBAuditSink(sm),
        call_counter=DBCallCounter(sm),
        wait=lambda _state: 0.0,
    )


@pytest.fixture
def container(
    sm: async_sessionmaker[AsyncSession], registry: PromptRegistry, gateway: LLMGateway
) -> Container:
    return build_container(sm, registry, gateway)


@pytest.fixture
async def client(container: Container) -> AsyncIterator[httpx.AsyncClient]:
    limiter.reset()
    app = create_app(container)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def register(client: httpx.AsyncClient, email: str = "user@example.com") -> dict[str, str]:
    r = await client.post(
        "/auth/register", json={"name": "Test User", "email": email, "password": "password123"}
    )
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def ready_session(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    *,
    interview_type: str = "mixed",
    config: dict[str, Any] | None = None,
    jd_text: str | None = None,
) -> str:
    body: dict[str, Any] = {
        "role": "Backend Engineer",
        "experience_level": "mid",
        "interview_type": interview_type,
        "difficulty": "medium",
        "config": {"num_questions": 4, **(config or {})},
    }
    if jd_text is not None:
        body["jd_text"] = jd_text
    r = await client.post("/sessions", json=body, headers=headers)
    assert r.status_code == 201, r.text
    sid = str(r.json()["id"])
    r = await client.post(f"/sessions/{sid}/analyze-role", headers=headers)
    assert r.status_code == 200, r.text
    r = await client.post(f"/sessions/{sid}/blueprint", headers=headers)
    assert r.status_code == 200, r.text
    return sid


async def started_session(
    client: httpx.AsyncClient, headers: dict[str, str], **kwargs: Any
) -> tuple[str, dict[str, Any]]:
    sid = await ready_session(client, headers, **kwargs)
    r = await client.post(f"/sessions/{sid}/start", headers=headers)
    assert r.status_code == 201, r.text
    return sid, r.json()


async def answer(
    client: httpx.AsyncClient, headers: dict[str, str], sid: str, turn_id: str, text_: str
) -> httpx.Response:
    return await client.post(
        f"/sessions/{sid}/turns",
        json={"turn_id": turn_id, "candidate_text": text_},
        headers=headers,
    )


async def run_to_completion(
    client: httpx.AsyncClient, headers: dict[str, str], sid: str, first: dict[str, Any]
) -> list[dict[str, Any]]:
    nxt = first
    seen = []
    for _ in range(60):
        r = await answer(client, headers, sid, nxt["turn_id"], STRONG_ANSWER)
        assert r.status_code == 200, r.text
        body = r.json()
        seen.append(body)
        nxt = body["next"]
        if body["session"]["completed"]:
            return seen
    raise AssertionError("interview did not terminate")
