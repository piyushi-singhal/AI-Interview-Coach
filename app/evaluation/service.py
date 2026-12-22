"""Report generation and post-hoc re-evaluation services (Spec §10.5, §10.8)."""

from __future__ import annotations

import uuid
from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.enums import EvaluatorVariant, SessionStatus
from app.core.errors import ConflictError, ForbiddenPhaseError, NoEvaluationsError, NotFoundError
from app.db.models import Report, Session
from app.db.repositories import (
    EvaluationRepository,
    QuestionRepository,
    ReportRepository,
    RoleProfileRepository,
    SessionRepository,
    TurnRepository,
)
from app.evaluation.evaluator import EvaluationEngine, ThreadTurn
from app.evaluation.evaluator import EvaluatorContext as _EvaluatorContext
from app.evaluation.report import QuestionOutcome, ReportEngine, select_final_evaluation

logger = structlog.get_logger("report_service")

_FINISHED = (SessionStatus.COMPLETED, SessionStatus.ABANDONED)


def _session_variant(sess: Session) -> str:
    from app.interview.state import SessionConfig

    return SessionConfig.from_dict(sess.config).evaluator_variant


def report_out(report: Report, coverage: dict[str, int]) -> dict[str, Any]:
    return {
        "session_id": str(report.session_id),
        "overall_score": float(report.overall_score),
        "category_scores": report.category_scores,
        "competency_scores": report.competency_scores,
        "summary": report.summary,
        "strengths": report.strengths,
        "improvement_areas": report.improvement_areas,
        "action_plan": report.action_plan,
        "strongest_answers": report.strongest_answers,
        "weakest_answers": report.weakest_answers,
        "repeated_gaps": report.repeated_gaps,
        "practice_questions": report.practice_questions,
        "coverage": coverage,
        "disclaimer": report.disclaimer,
        "prompt_version_id": report.prompt_version_id,
        "created_at": report.created_at.isoformat(),
    }


class ReportService:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        engine: ReportEngine,
        evaluator: EvaluationEngine,
    ) -> None:
        self.sm = sessionmaker
        self.engine = engine
        self.evaluator = evaluator

    async def _session(self, db: AsyncSession, sid: uuid.UUID, uid: uuid.UUID) -> Session:
        sess = await SessionRepository.get_for_user(db, sid, uid)
        if sess is None:
            raise NotFoundError("Session not found")
        return sess

    async def _outcomes(
        self, db: AsyncSession, sess: Session
    ) -> tuple[list[QuestionOutcome], int, list[str]]:
        variant = _session_variant(sess)
        evals = await EvaluationRepository.list_for_session(db, sess.id, variant)
        turns = await TurnRepository.list_for_session(db, sess.id)
        turn_no = {t.id: t.turn_no for t in turns}
        questions = await QuestionRepository.list_for_session(db, sess.id)
        rp = await RoleProfileRepository.get(db, sess.id)
        comp_names = {c["id"]: c["name"] for c in (rp.competencies if rp else [])}
        by_question: dict[uuid.UUID, list[Any]] = {}
        for ev in sorted(evals, key=lambda e: turn_no.get(e.turn_id, 0)):
            by_question.setdefault(ev.question_id, []).append(ev)
        outcomes = []
        for q in questions:
            final = select_final_evaluation(by_question.get(q.id, []))
            if final is None:
                continue
            outcomes.append(
                QuestionOutcome(
                    question_id=str(q.id),
                    sequence_no=q.sequence_no,
                    competency=q.competency,
                    competency_name=comp_names.get(q.competency, q.competency),
                    category=q.category,
                    question_text=q.question_text,
                    score=final.score,  # type: ignore[attr-defined]
                    communication_score=final.communication_score,  # type: ignore[attr-defined]
                    strengths=list(final.strengths),  # type: ignore[attr-defined]
                    gaps=list(final.gaps),  # type: ignore[attr-defined]
                    evidence=list(final.evidence),  # type: ignore[attr-defined]
                    suggested_improvement=final.suggested_improvement,  # type: ignore[attr-defined]
                )
            )
        asked = [t.interviewer_text for t in turns] + [q.question_text for q in questions]
        return outcomes, len(questions), asked

    async def coverage(self, db: AsyncSession, sess: Session) -> dict[str, int]:
        outcomes, planned, _ = await self._outcomes(db, sess)
        return {"answered": len(outcomes), "planned": planned}

    async def get_report(self, session_id: uuid.UUID, user_id: uuid.UUID) -> dict[str, Any]:
        async with self.sm() as db:
            sess = await self._session(db, session_id, user_id)
            report = await ReportRepository.get(db, session_id)
            if report is None:
                raise NotFoundError("Report not found")
            return report_out(report, await self.coverage(db, sess))

    async def generate(
        self, session_id: uuid.UUID, user_id: uuid.UUID, regenerate: bool = False
    ) -> tuple[dict[str, Any], bool]:
        async with self.sm() as db:
            sess = await self._session(db, session_id, user_id)
            if sess.status not in _FINISHED:
                raise ConflictError(message="A report is available once the interview has ended")
            existing = await ReportRepository.get(db, session_id)
            if existing is not None and not regenerate:
                return report_out(existing, await self.coverage(db, sess)), False
            outcomes, planned, asked = await self._outcomes(db, sess)
            if not outcomes:
                raise NoEvaluationsError()
            rp = await RoleProfileRepository.get(db, session_id)
            role_title = rp.title if rp else sess.role
            level, itype = sess.experience_level, sess.interview_type

        final, pv_id = await self.engine.build(
            session_id=session_id,
            role_title=role_title,
            experience_level=level,
            interview_type=itype,
            outcomes=outcomes,
            planned=planned,
            asked_questions=asked,
        )
        data = final.model_dump(mode="json")
        async with self.sm() as db, db.begin():
            report = await ReportRepository.upsert(
                db,
                {
                    "session_id": session_id,
                    "overall_score": data["overall_score"],
                    "category_scores": data["category_scores"],
                    "competency_scores": data["competency_scores"],
                    "summary": data["summary"],
                    "strengths": data["strengths"],
                    "improvement_areas": data["improvement_areas"],
                    "action_plan": data["action_plan"],
                    "strongest_answers": data["strongest_answers"],
                    "weakest_answers": data["weakest_answers"],
                    "repeated_gaps": data["repeated_gaps"],
                    "practice_questions": data["practice_questions"],
                    "disclaimer": data["disclaimer"],
                    "prompt_version_id": pv_id,
                },
            )
            out = report_out(report, data["coverage"])
        logger.info("report_generated", session_id=str(session_id))
        return out, True

    async def reevaluate(
        self, session_id: uuid.UUID, user_id: uuid.UUID, turn_id: uuid.UUID, variant: str | None
    ) -> dict[str, Any]:
        from app.interview.context import build_evaluator_context
        from app.interview.orchestrator import evaluation_public, evaluation_values
        from app.interview.state import SessionConfig

        async with self.sm() as db:
            sess = await self._session(db, session_id, user_id)
            cfg = SessionConfig.from_dict(sess.config)
            if sess.status not in _FINISHED and not cfg.show_live_feedback:
                raise ForbiddenPhaseError("Evaluations are available after the interview ends")
            turn = await TurnRepository.get_in_session(db, session_id, turn_id)
            if turn is None or turn.question_id is None or turn.candidate_text is None:
                raise NotFoundError("Answered turn not found")
            question = await QuestionRepository.get(db, turn.question_id)
            assert question is not None
            thread = await TurnRepository.list_for_question(db, question.id, turn.turn_no)
            rp = await RoleProfileRepository.get(db, session_id)
            ctx: _EvaluatorContext = build_evaluator_context(
                session=sess,
                role_title=rp.title if rp else sess.role,
                competencies=rp.competencies if rp else [],
                question=question,
                thread=thread,
            )
        chosen = EvaluatorVariant(variant or cfg.evaluator_variant)
        result = await self.evaluator.evaluate(ctx, chosen, session_id=session_id, turn_id=turn_id)
        async with self.sm() as db, db.begin():
            await EvaluationRepository.upsert(
                db, evaluation_values(result, turn, session_id, question.id)
            )
        async with self.sm() as db:
            row = await EvaluationRepository.get_for_turn(db, turn_id, chosen.value)
            assert row is not None
            return {"turn_id": str(turn_id), **evaluation_public(row)}


__all__ = ["ReportService", "ThreadTurn", "report_out"]
