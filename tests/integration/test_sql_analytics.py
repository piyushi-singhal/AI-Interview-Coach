"""Each analytics query (Spec §8.6) against seeded fixtures with hand-computed results."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db import analytics_sql as q
from app.db.models import (
    Evaluation,
    EvaluationRun,
    LLMCall,
    PromptVersion,
    Question,
    Report,
    Session,
    Turn,
    User,
)

T0 = datetime(2026, 10, 5, 12, tzinfo=UTC)


async def seed(sm: async_sessionmaker[AsyncSession]) -> uuid.UUID:
    uid = uuid.uuid4()
    async with sm() as db, db.begin():
        db.add(User(id=uid, name="A", email="a@example.com", password_hash="x"))
        db.add(User(id=uuid.uuid4(), name="B", email="b@example.com", password_hash="x"))
        pv = PromptVersion(
            name="evaluator.few_shot",
            version=1,
            content_hash="h",
            strategy="few_shot",
            template="t",
        )
        db.add(pv)
        await db.flush()
        specs = [
            (T0, 3.0, {"technical": 3.0, "communication": 4.0}, [2, 3]),
            (T0 + timedelta(days=40), 3.5, {"technical": 4.0, "communication": 3.0}, [3, 4]),
        ]
        for i, (ended, overall, cats, scores) in enumerate(specs):
            sid = uuid.uuid4()
            db.add(
                Session(
                    id=sid,
                    user_id=uid,
                    role="Backend Engineer",
                    experience_level="mid",
                    interview_type="mixed",
                    difficulty="medium",
                    status="completed",
                    config={},
                    ended_at=ended,
                    question_index=2,
                    turn_count=4,
                )
            )
            await db.flush()
            for seq, score in enumerate(scores, start=1):
                qid = uuid.uuid4()
                comp = "python" if seq == 1 else "debugging"
                db.add(
                    Question(
                        id=qid,
                        session_id=sid,
                        sequence_no=seq,
                        stage="core",
                        competency=comp,
                        category="technical" if seq == 1 else "problem_solving",
                        difficulty="medium",
                        question_type="technical",
                        question_text=f"Q{seq}",
                        objective="objective text",
                        expected_evidence=["a", "b"],
                        max_follow_ups=1,
                    )
                )
                await db.flush()
                tid = uuid.uuid4()
                db.add(
                    Turn(
                        id=tid,
                        session_id=sid,
                        question_id=qid,
                        turn_no=seq * 2 - 1,
                        stage="core",
                        message_type="question",
                        interviewer_text="q",
                        candidate_text="a",
                    )
                )
                fu = uuid.uuid4()
                db.add(
                    Turn(
                        id=fu,
                        session_id=sid,
                        question_id=qid,
                        turn_no=seq * 2,
                        stage="core",
                        message_type="follow_up",
                        is_follow_up=(seq == 1),
                        interviewer_text="f",
                        candidate_text="a",
                    )
                )
                await db.flush()
                db.add(
                    Evaluation(
                        turn_id=tid,
                        session_id=sid,
                        question_id=qid,
                        rubric_version="rubric.v1",
                        prompt_version_id=pv.id,
                        evaluator_variant="few_shot",
                        score=1,
                        communication_score=1,
                        score_rationale="first",
                        follow_up_needed=True,
                        gaps=["No metrics"],
                        created_at=ended - timedelta(minutes=10),
                    )
                )
                db.add(
                    Evaluation(
                        turn_id=fu,
                        session_id=sid,
                        question_id=qid,
                        rubric_version="rubric.v1",
                        prompt_version_id=pv.id,
                        evaluator_variant="few_shot",
                        score=score,
                        communication_score=3,
                        score_rationale="final",
                        follow_up_needed=False,
                        gaps=["no metrics"] if i == 0 else [],
                        created_at=ended - timedelta(minutes=5),
                    )
                )
            db.add(
                Report(
                    session_id=sid,
                    overall_score=overall,
                    category_scores=cats,
                    competency_scores=[],
                    summary="s",
                    strengths=[],
                    improvement_areas=[],
                    action_plan=[],
                    strongest_answers=[],
                    weakest_answers=[],
                    repeated_gaps=[],
                    practice_questions=[],
                    disclaimer="d",
                )
            )
        for latency in (100, 200, 300, 400):
            db.add(
                LLMCall(
                    purpose="evaluator",
                    provider="fake",
                    model="fake",
                    latency_ms=latency,
                    schema_valid_first_try=latency != 400,
                    status="ok",
                )
            )
        db.add(
            EvaluationRun(
                prompt_versions={"evaluator.few_shot": 1},
                evaluator_variant="few_shot",
                dataset_version="evaluator_cases.v1",
                provider="fake",
                model="fake",
                metrics={
                    "evaluation_agreement_tolerant": 0.9,
                    "unsupported_claim_rate": 0.05,
                    "schema_validity_first_pass": 1.0,
                },
            )
        )
    return uid


async def test_queries(sm: async_sessionmaker[AsyncSession]) -> None:
    uid = await seed(sm)
    async with sm() as db:
        trend = await q.run_query(db, q.SCORE_TREND, user_id=uid)
        assert [r["overall_score"] for r in trend] == [3.0, 3.5]
        assert trend[0]["delta_vs_previous"] is None and trend[1]["delta_vs_previous"] == 0.5

        cats = await q.run_query(db, q.CATEGORY_TREND, user_id=uid)
        assert [(r["month"][:7], r["category"], r["avg_score"]) for r in cats] == [
            ("2026-10", "communication", 4.0),
            ("2026-10", "technical", 3.0),
            ("2026-11", "communication", 3.0),
            ("2026-11", "technical", 4.0),
        ]

        weakest = await q.run_query(db, q.WEAKEST_COMPETENCIES, user_id=uid)
        # final evals: python -> 2, 3 (avg 2.5); debugging -> 3, 4 (avg 3.5)
        assert [(r["competency"], r["avg_score"], r["n_questions"]) for r in weakest] == [
            ("python", 2.5, 2),
            ("debugging", 3.5, 2),
        ]

        gaps = await q.run_query(db, q.REPEATED_GAPS, user_id=uid)
        # "No metrics" x4 (first evals) + "no metrics" x2 (session 1 finals) -> 6 after lower()
        assert gaps == [{"gap": "no metrics", "occurrences": 6}]

        fu = await q.run_query(db, q.FOLLOW_UP_STATS, user_id=uid)
        assert (
            sorted((r["follow_ups"], r["primary_questions"], r["follow_up_ratio"]) for r in fu)
            == [(1, 3, 0.33)] * 2
        )

        lat = await q.run_query(db, q.LLM_LATENCY)
        assert (
            lat[0]["calls"] == 4
            and lat[0]["p50_ms"] == 250.0
            and lat[0]["schema_valid_first_try_pct"] == 75.0
        )

        runs = await q.run_query(db, q.PROMPT_VARIANT_COMPARISON)
        assert runs[0]["agreement"] == 0.9 and runs[0]["evaluator_variant"] == "few_shot"

        assert await q.run_query(db, q.SCORE_TREND, user_id=uuid.uuid4()) == []
