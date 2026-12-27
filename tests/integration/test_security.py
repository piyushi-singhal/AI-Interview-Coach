"""Auth, limits, cost guard and content-free logging (Spec §18.2 test_security)."""

import logging
import time
from datetime import timedelta

import httpx
import pytest
import structlog

from app.core.config import EXAMPLE_JWT_SECRET, Settings, settings
from app.core.enums import AppEnv
from app.core.errors import UnauthorizedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.db.models import LLMCall
from tests.conftest import STRONG_ANSWER, answer, register, started_session


def test_password_hashing() -> None:
    h = hash_password("correct horse battery")
    assert h != "correct horse battery" and h.startswith("$2")
    assert verify_password("correct horse battery", h)
    assert not verify_password("wrong", h)


def test_jwt_expiry_and_tamper() -> None:
    token = create_access_token("u1", "a@b.c")
    assert decode_access_token(token)["sub"] == "u1"
    with pytest.raises(UnauthorizedError):
        decode_access_token(token[:-2] + ("A" if token[-1] != "A" else "B") + token[-1])
    expired = create_access_token("u1", "a@b.c", expires_delta=timedelta(seconds=-5))
    with pytest.raises(UnauthorizedError, match="expired"):
        decode_access_token(expired)


async def test_bad_token_is_401(client: httpx.AsyncClient) -> None:
    r = await client.get("/auth/me", headers={"Authorization": "Bearer nonsense"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"


async def test_auth_rate_limit_429(client: httpx.AsyncClient) -> None:
    statuses = []
    for _ in range(12):
        r = await client.post(
            "/auth/login", json={"email": "x@example.com", "password": "password123"}
        )
        statuses.append(r.status_code)
    assert statuses.count(429) >= 1
    last = r
    assert last.json()["error"]["code"] == "rate_limited" and last.headers["Retry-After"]


async def test_daily_session_cap(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "MAX_SESSIONS_PER_USER_PER_DAY", 2)
    h = await register(client)
    body = {
        "role": "Engineer",
        "experience_level": "mid",
        "interview_type": "mixed",
        "difficulty": "easy",
    }
    for _ in range(2):
        assert (await client.post("/sessions", json=body, headers=h)).status_code == 201
    r = await client.post("/sessions", json=body, headers=h)
    assert r.status_code == 429 and r.json()["error"]["code"] == "rate_limited"


async def test_global_llm_budget_503(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = await register(client)
    r = await client.post(
        "/sessions",
        json={
            "role": "Engineer",
            "experience_level": "mid",
            "interview_type": "mixed",
            "difficulty": "easy",
        },
        headers=h,
    )
    monkeypatch.setattr(settings, "GLOBAL_DAILY_LLM_CALL_BUDGET", 0)
    r = await client.post(f"/sessions/{r.json()['id']}/analyze-role", headers=h)
    assert r.status_code == 503 and r.json()["error"]["code"] == "llm_budget_exhausted"


async def test_per_session_llm_cap(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = await register(client)
    sid, first = await started_session(client, h)
    monkeypatch.setattr(
        settings, "MAX_LLM_CALLS_PER_SESSION", 3
    )  # analyze + blueprint + opening used
    r = await answer(client, h, sid, first["turn_id"], STRONG_ANSWER)
    assert r.status_code == 503


async def test_logs_contain_no_candidate_text(client: httpx.AsyncClient) -> None:
    marker = f"UNIQUEMARKER{int(time.time())}"
    captured: list[str] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            captured.append(self.format(record))

    handler = Capture()
    handler.setFormatter(
        logging.getLogger().handlers[0].formatter if logging.getLogger().handlers else None
    )
    logging.getLogger().addHandler(handler)
    try:
        with structlog.testing.capture_logs() as structured:
            h = await register(client)
            sid, first = await started_session(client, h, jd_text=f"Job description {marker} " * 5)
            await answer(client, h, sid, first["turn_id"], f"{STRONG_ANSWER} {marker}")
    finally:
        logging.getLogger().removeHandler(handler)
    assert structured, "expected structured log events"
    assert marker not in str(structured)
    assert marker not in "\n".join(captured)


def test_llm_calls_has_no_content_columns() -> None:
    columns = {c.name for c in LLMCall.__table__.columns}
    for forbidden in ("prompt", "response", "content", "text", "output", "input"):
        assert not any(c == forbidden or c.endswith("_" + forbidden) for c in columns), columns


def test_production_startup_checks() -> None:
    bad = Settings(
        APP_ENV=AppEnv.PRODUCTION, JWT_SECRET=EXAMPLE_JWT_SECRET, LOG_CONTENT=True, CORS_ORIGINS="*"
    )
    assert len(bad.production_problems()) == 3
    good = Settings(
        APP_ENV=AppEnv.PRODUCTION, JWT_SECRET="z" * 40, CORS_ORIGINS="https://coach.example"
    )
    assert good.production_problems() == []


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (
            "postgres://u:p@db.host:5432/coach?sslmode=require",
            "postgresql+asyncpg://u:p@db.host:5432/coach?ssl=require",
        ),
        ("postgresql://u:p@db.host/coach", "postgresql+asyncpg://u:p@db.host/coach"),
        (
            "postgresql://u:p@ep-x.neon.tech/neondb?sslmode=require&channel_binding=require",
            "postgresql+asyncpg://u:p@ep-x.neon.tech/neondb?ssl=require",
        ),
        ("postgresql+asyncpg://u:p@db.host/coach", "postgresql+asyncpg://u:p@db.host/coach"),
    ],
)
def test_database_url_normalised_for_asyncpg(given: str, expected: str) -> None:
    assert Settings(DATABASE_URL=given).DATABASE_URL == expected
