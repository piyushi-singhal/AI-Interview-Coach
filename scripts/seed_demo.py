"""Seed demo data with FakeLLMProvider (Spec §8.7). Usage: python scripts/seed_demo.py

Creates `demo@example.com` (name "Demo User", password "demo-password") with two completed
sample sessions and reports, so the dashboard works without API keys. Re-running replaces
the demo user. All content is clearly fake demo data.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings  # noqa: E402
from app.core.enums import Provider  # noqa: E402
from app.core.llm_gateway import FakeLLMProvider, LLMGateway  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.audit import DBAuditSink  # noqa: E402
from app.db.database import create_engine, create_sessionmaker  # noqa: E402
from app.db.repositories import SessionRepository, UserRepository  # noqa: E402
from app.interview.orchestrator import AnswerSubmission  # noqa: E402
from app.main import build_container, load_registry  # noqa: E402

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo-password"

ANSWERS = [
    [
        "I recently built an internal search service in Python and owned the indexing pipeline end to end.",
        "I'd start by writing down the interfaces and the data flow, then split the work into small reviewable pieces.",
        "I'd confirm it with metrics.",
        "When a release broke checkout, I rolled back first, then reproduced the bug from logs and added a regression test.",
    ],
    [
        "I built an internal search service in Python and personally owned indexing, ranking and the deployment pipeline. "
        "We measured relevance with a labelled set of 200 queries and improved click-through by about twelve percent.",
        "I write a short design note with two options and their trade-offs, agree the interfaces with reviewers, then deliver in "
        "small pull requests behind a feature flag so each step can be verified and rolled back independently.",
        "I would compare traces before and after the upgrade, find the span that grew, fix the slow query and confirm in a canary "
        "that p95 latency returned to the previous baseline before rolling out to everyone.",
        "A teammate and I disagreed about adding a queue. I prototyped a simpler option over two days, we compared load test "
        "numbers together and chose the prototype. I learned to propose time-boxed experiments instead of debating.",
    ],
]


async def main() -> None:
    engine = create_engine()
    sm = create_sessionmaker(engine)
    registry = await load_registry(sm)
    gateway = LLMGateway(providers={Provider.FAKE: FakeLLMProvider()}, audit_sink=DBAuditSink(sm))
    # Force the fake provider regardless of .env so seeding never spends API credits.
    for purpose in ("ROLE_ANALYSIS", "BLUEPRINT", "INTERVIEWER", "EVALUATOR", "REPORT", "JUDGE"):
        setattr(settings, f"{purpose}_PROVIDER", Provider.FAKE)
    container = build_container(sm, registry, gateway)

    async with sm() as db, db.begin():
        existing = await UserRepository.get_by_email(db, DEMO_EMAIL)
        if existing is not None:
            await UserRepository.delete(db, existing.id)
        user = await UserRepository.create(
            db, "Demo User", DEMO_EMAIL, hash_password(DEMO_PASSWORD)
        )
        user_id = user.id

    for attempt, answers in enumerate(ANSWERS, start=1):
        async with sm() as db, db.begin():
            sess = await SessionRepository.create(
                db,
                user_id=user_id,
                role="Backend Engineer",
                experience_level="mid",
                interview_type="mixed",
                difficulty="medium",
                config={
                    "num_questions": 4,
                    "max_follow_ups_per_question": 1,
                    "max_total_follow_ups": 2,
                    "evaluator_variant": "few_shot",
                    "follow_up_score_ceiling": settings.FOLLOW_UP_SCORE_CEILING,
                },
            )
            sid = sess.id
        await container.setup.analyze_role(sid, user_id, None)
        await container.setup.build_blueprint(sid, user_id, None)
        view = await container.orchestrator.start_interview(sid, user_id)
        i = 0
        while view.turn.message_type != "closing":
            text = answers[min(i, len(answers) - 1)]
            outcome = await container.orchestrator.process_answer(
                sid, user_id, AnswerSubmission(turn_id=view.turn.id, candidate_text=text)
            )
            view = outcome.next_turn
            i += 1
        report, _ = await container.reports.generate(sid, user_id)
        print(f"demo session {attempt}: {sid} overall={report['overall_score']}")

    await engine.dispose()
    print(f"Seeded demo user {DEMO_EMAIL} / {DEMO_PASSWORD} (fake LLM content, demo only)")


if __name__ == "__main__":
    asyncio.run(main())
