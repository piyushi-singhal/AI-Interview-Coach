"""End-to-end API behaviour with FakeLLMProvider (Spec §18.2 test_api)."""

import uuid

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Evaluation, LLMCall, Question, Turn
from tests.conftest import (
    STRONG_ANSWER,
    answer,
    ready_session,
    register,
    run_to_completion,
    started_session,
)


async def test_happy_path(client: httpx.AsyncClient) -> None:
    h = await register(client)
    r = await client.post(
        "/auth/login", json={"email": "user@example.com", "password": "password123"}
    )
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"
    assert (await client.get("/auth/me", headers=h)).json()["email"] == "user@example.com"

    sid, first = await started_session(client, h, config={"num_questions": 6})
    assert first["message_type"] == "opening" and first["question_number"] == 1
    assert first["total_questions"] == 6

    bodies = await run_to_completion(client, h, sid, first)
    for body in bodies:
        assert "evaluation" not in body or body["evaluation"] is None
        assert "score" not in str(body["next"])

    r = await client.post(f"/sessions/{sid}/report", headers=h)
    assert r.status_code == 201
    report = r.json()
    assert 1 <= report["overall_score"] <= 5
    assert report["disclaimer"].startswith("This score is a practice signal")
    assert report["coverage"] == {"answered": 6, "planned": 6}
    assert (await client.post(f"/sessions/{sid}/report", headers=h)).status_code == 200
    assert (
        await client.post(f"/sessions/{sid}/report?regenerate=true", headers=h)
    ).status_code == 201
    assert (await client.get(f"/sessions/{sid}/report", headers=h)).status_code == 200

    transcript = (await client.get(f"/sessions/{sid}/turns", headers=h)).json()["items"]
    answered = [t for t in transcript if t["candidate_text"]]
    assert all(t["evaluation"] is not None for t in answered)

    a = (await client.get("/analytics/sessions", headers=h)).json()
    assert set(a) == {
        "sessions",
        "category_trend",
        "weakest_competencies",
        "repeated_gaps",
        "follow_up_stats",
    }
    assert a["sessions"][0]["session_id"] == sid

    listed = (await client.get("/sessions?status=completed", headers=h)).json()
    assert listed["total"] == 1 and listed["items"][0]["has_report"] is True


async def test_blueprint_summary_never_leaks_question_text(
    client: httpx.AsyncClient, sm: async_sessionmaker[AsyncSession]
) -> None:
    h = await register(client)
    r = await client.post(
        "/sessions",
        json={
            "role": "Data Engineer",
            "experience_level": "junior",
            "interview_type": "technical",
            "difficulty": "easy",
        },
        headers=h,
    )
    sid = r.json()["id"]
    profile = (await client.post(f"/sessions/{sid}/analyze-role", headers=h)).json()
    assert profile["source"] == "role_only" and 4 <= len(profile["competencies"]) <= 8
    summary = (await client.post(f"/sessions/{sid}/blueprint", headers=h)).json()
    assert summary["total_questions"] == 8
    assert summary["stages"] == {"warmup": 1, "core": 4, "scenario": 2, "behavioral": 1}
    async with sm() as db:
        texts = (
            (
                await db.execute(
                    select(Question.question_text).where(Question.session_id == uuid.UUID(sid))
                )
            )
            .scalars()
            .all()
        )
    blob = str(summary)
    assert texts and not any(t in blob for t in texts)
    assert "expected_evidence" not in blob and "objective" not in blob


async def test_reanalyze_resets_ready_session_to_draft(client: httpx.AsyncClient) -> None:
    h = await register(client)
    sid = await ready_session(client, h)
    assert (await client.get(f"/sessions/{sid}", headers=h)).json()["status"] == "ready"
    await client.post(f"/sessions/{sid}/analyze-role", headers=h)
    s = (await client.get(f"/sessions/{sid}", headers=h)).json()
    assert s["status"] == "draft" and s["state"]["total_questions"] == 0


async def test_other_users_session_is_404(client: httpx.AsyncClient) -> None:
    owner = await register(client, "owner@example.com")
    other = await register(client, "other@example.com")
    sid = await ready_session(client, owner)
    for method, path in [
        ("GET", f"/sessions/{sid}"),
        ("POST", f"/sessions/{sid}/start"),
        ("GET", f"/sessions/{sid}/turns"),
        ("POST", f"/sessions/{sid}/report"),
        ("DELETE", f"/sessions/{sid}"),
    ]:
        r = await client.request(method, path, headers=other)
        assert r.status_code == 404, (method, path)
        assert r.json()["error"]["code"] == "not_found"
    assert (await client.get("/sessions/not-a-uuid", headers=owner)).status_code == 404


async def test_evaluate_endpoint_phase_rules(client: httpx.AsyncClient) -> None:
    h = await register(client)
    sid, first = await started_session(client, h)
    await answer(client, h, sid, first["turn_id"], STRONG_ANSWER)
    r = await client.post(f"/sessions/{sid}/evaluate/{first['turn_id']}", headers=h)
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden_phase"
    await client.patch(f"/sessions/{sid}/status", json={"status": "completed"}, headers=h)
    r = await client.post(
        f"/sessions/{sid}/evaluate/{first['turn_id']}?variant=zero_shot", headers=h
    )
    assert r.status_code == 200 and r.json()["evaluator_variant"] == "zero_shot"


async def test_input_limits(client: httpx.AsyncClient) -> None:
    h = await register(client)
    sid, first = await started_session(client, h)
    r = await answer(client, h, sid, first["turn_id"], "x" * 4001)
    assert r.status_code == 413 and r.json()["error"]["code"] == "payload_too_large"
    r = await answer(client, h, sid, first["turn_id"], "   ")
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    r = await answer(client, h, sid, first["turn_id"], "")
    assert r.status_code == 422
    r = await client.post(
        "/sessions",
        json={
            "role": "Engineer",
            "experience_level": "mid",
            "interview_type": "mixed",
            "difficulty": "easy",
            "jd_text": "j" * 8001,
        },
        headers=h,
    )
    assert r.status_code == 413


async def test_error_envelope_shape(client: httpx.AsyncClient) -> None:
    for r in [
        await client.get("/auth/me"),
        await client.post(
            "/auth/login", json={"email": "nobody@example.com", "password": "password123"}
        ),
        await client.post("/auth/register", json={"name": "x", "email": "bad", "password": "1"}),
        await client.get("/no-such-route"),
    ]:
        body = r.json()
        assert set(body["error"]) == {"code", "message", "details", "request_id"}
        assert r.headers["X-Request-ID"] == body["error"]["request_id"]


async def test_duplicate_email(client: httpx.AsyncClient) -> None:
    await register(client)
    r = await client.post(
        "/auth/register", json={"name": "A", "email": "USER@example.com", "password": "password123"}
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"


async def test_resume_info_and_hidden_evaluations(client: httpx.AsyncClient) -> None:
    h = await register(client)
    sid, first = await started_session(client, h)
    s = (await client.get(f"/sessions/{sid}", headers=h)).json()
    assert s["open_turn"]["turn_id"] == first["turn_id"]
    await answer(client, h, sid, first["turn_id"], STRONG_ANSWER)
    items = (await client.get(f"/sessions/{sid}/turns", headers=h)).json()["items"]
    assert all(t["evaluation"] is None for t in items)


async def test_live_feedback_flag_returns_evaluation(client: httpx.AsyncClient) -> None:
    h = await register(client)
    sid, first = await started_session(client, h, config={"show_live_feedback": True})
    body = (await answer(client, h, sid, first["turn_id"], STRONG_ANSWER)).json()
    assert body["evaluation"]["score"] == 4 and "follow_up_reason" not in body["evaluation"]


async def test_delete_session_and_account_cascade(
    client: httpx.AsyncClient, sm: async_sessionmaker[AsyncSession]
) -> None:
    h = await register(client)
    sid, first = await started_session(client, h)
    await answer(client, h, sid, first["turn_id"], STRONG_ANSWER)
    assert (await client.delete(f"/sessions/{sid}", headers=h)).status_code == 204
    async with sm() as db:
        assert (await db.execute(select(func.count()).select_from(Turn))).scalar() == 0
        assert (await db.execute(select(func.count()).select_from(Evaluation))).scalar() == 0
        assert (
            await db.execute(
                select(func.count()).select_from(LLMCall).where(LLMCall.session_id.is_not(None))
            )
        ).scalar() == 0
        assert (await db.execute(select(func.count()).select_from(LLMCall))).scalar() > 0
    sid2 = await ready_session(client, h)
    assert (await client.delete("/auth/me", headers=h)).status_code == 204
    assert (await client.get(f"/sessions/{sid2}", headers=h)).status_code == 401


async def test_abandon_rules(client: httpx.AsyncClient) -> None:
    h = await register(client)
    sid = await ready_session(client, h)
    r = await client.patch(f"/sessions/{sid}/status", json={"status": "abandoned"}, headers=h)
    assert r.json()["status"] == "abandoned"
    r = await client.patch(f"/sessions/{sid}/status", json={"status": "abandoned"}, headers=h)
    assert r.status_code == 409
    r = await client.post(f"/sessions/{sid}/report", headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "no_evaluations"


async def test_system_endpoints(client: httpx.AsyncClient) -> None:
    health = (await client.get("/health")).json()
    assert health["status"] == "ok" and health["active_prompts"]["interviewer"] == 2
    cfg = (await client.get("/config/public")).json()
    assert cfg["stt_server_enabled"] is False and cfg["max_answer_chars"] == 4000
    h = await register(client)
    prompts = (await client.get("/prompts", headers=h)).json()["items"]
    assert prompts and all("system" not in p and "user" not in p for p in prompts)
    assert (await client.get("/evaluation-runs", headers=h)).json() == {"items": []}
