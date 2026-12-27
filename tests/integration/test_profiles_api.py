"""/profiles API and resume-anchored sessions end to end (addendum E1 §1.6-§1.7)."""

import json

import httpx
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.llm_gateway import FakeLLMProvider
from app.db.models import CandidateProfileRecord, LLMCall, Question
from tests.conftest import answer, register
from tests.fixtures.resumes import RESUME_TEXT, make_docx, make_pdf


async def _upload_text(client: httpx.AsyncClient, h: dict[str, str]) -> httpx.Response:
    return await client.post("/profiles", json={"text": RESUME_TEXT, "label": "SWE"}, headers=h)


async def test_upload_text_then_same_resume_returns_saved_profile(
    client: httpx.AsyncClient, sm: async_sessionmaker[AsyncSession]
) -> None:
    h = await register(client)
    r = await _upload_text(client, h)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["label"] == "SWE"
    assert [p["name"] for p in body["profile"]["projects"]] == ["Ledgerline", "Tidepool"]
    assert body["profile"]["projects"][0]["claimed_metrics"] == ["4,200+ rps", "40 ms"]
    again = await _upload_text(client, h)
    assert again.status_code == 200 and again.json()["id"] == body["id"]
    async with sm() as db:
        calls = (
            await db.execute(select(LLMCall).where(LLMCall.purpose == "candidate_profile"))
        ).scalars()
        assert len(list(calls)) == 1  # the second upload did not call the model
        row = await db.get(CandidateProfileRecord, __import__("uuid").UUID(body["id"]))
        assert row is not None
        assert "violet-harbour-1729" not in json.dumps(row.profile)  # raw text is not stored
        stored = await db.execute(text("SELECT row_to_json(c)::text FROM candidate_profiles c"))
        assert all("violet-harbour" not in r for (r,) in stored)


async def test_upload_files(client: httpx.AsyncClient) -> None:
    h = await register(client)
    docx = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    for name, data, ctype in [
        ("cv.pdf", make_pdf(), "application/pdf"),
        ("cv.docx", make_docx(RESUME_TEXT + "\nExtra line"), docx),
    ]:
        r = await client.post("/profiles", files={"file": (name, data, ctype)}, headers=h)
        assert r.status_code == 201, r.text
        assert r.json()["profile"]["projects"][0]["name"] == "Ledgerline"
    bad = await client.post(
        "/profiles", files={"file": ("a.png", b"\x89PNG", "image/png")}, headers=h
    )
    assert bad.status_code == 415
    short = await client.post("/profiles", json={"text": "Just a name"}, headers=h)
    assert short.status_code == 422 and short.json()["error"]["code"] == "resume_unreadable"


async def test_edits_are_removal_only(client: httpx.AsyncClient) -> None:
    h = await register(client)
    created = (await _upload_text(client, h)).json()
    profile = created["profile"]
    profile["projects"] = profile["projects"][:1]
    r = await client.put(f"/profiles/{created['id']}", json={"profile": profile}, headers=h)
    assert r.status_code == 200 and len(r.json()["profile"]["projects"]) == 1
    profile["skills"].append("Rust")
    r = await client.put(f"/profiles/{created['id']}", json={"profile": profile}, headers=h)
    assert r.status_code == 422
    listed = (await client.get("/profiles", headers=h)).json()["items"]
    assert [p["id"] for p in listed] == [created["id"]]


async def test_profiles_are_private(client: httpx.AsyncClient) -> None:
    owner = await register(client, "owner@example.com")
    other = await register(client, "other@example.com")
    pid = (await _upload_text(client, owner)).json()["id"]
    assert (await client.get(f"/profiles/{pid}", headers=other)).status_code == 404
    assert (await client.delete(f"/profiles/{pid}", headers=other)).status_code == 404
    body = {
        "role": "Backend Engineer",
        "experience_level": "mid",
        "interview_type": "mixed",
        "difficulty": "medium",
        "config": {"num_questions": 6, "candidate_profile_id": pid},
    }
    assert (await client.post("/sessions", json=body, headers=other)).status_code == 404
    assert (await client.delete(f"/profiles/{pid}", headers=owner)).status_code == 204


async def test_session_with_profile_gets_anchored_questions(
    client: httpx.AsyncClient, sm: async_sessionmaker[AsyncSession]
) -> None:
    h = await register(client)
    pid = (await _upload_text(client, h)).json()["id"]
    body = {
        "role": "Backend Engineer",
        "experience_level": "mid",
        "interview_type": "mixed",
        "difficulty": "medium",
        "config": {"num_questions": 6, "candidate_profile_id": pid},
    }
    sid = (await client.post("/sessions", json=body, headers=h)).json()["id"]
    assert (await client.post(f"/sessions/{sid}/analyze-role", headers=h)).status_code == 200
    summary = (await client.post(f"/sessions/{sid}/blueprint", headers=h)).json()
    assert summary["anchored_questions"] == 2
    assert summary["anchored_to"] == ["Ledgerline", "Tidepool"]
    async with sm() as db:
        rows = (await db.execute(select(Question).where(Question.session_id == sid))).scalars()
        anchored = [q for q in rows if q.anchor]
        assert {q.stage for q in anchored} <= {"core", "scenario"}
        assert all(q.anchor["name"] in q.question_text for q in anchored)


async def test_non_answers_are_redirected_without_model_call(
    client: httpx.AsyncClient, fake: FakeLLMProvider
) -> None:
    from tests.conftest import started_session

    h = await register(client)
    sid, first = await started_session(client, h)
    before = sum(1 for name, _ in fake.calls if name.startswith("evaluator"))
    r = await answer(client, h, sid, first["turn_id"], "mgklethkh")
    nxt = r.json()["next"]
    assert nxt["is_follow_up"] is True and "answered the question" in nxt["message"]
    assert sum(1 for name, _ in fake.calls if name.startswith("evaluator")) == before
