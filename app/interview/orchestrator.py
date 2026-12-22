"""Conversation orchestrator (Spec §14.5-14.7).

`process_answer` is resumable/idempotent (D13): each phase is its own short transaction
and no DB transaction or row lock is held while an LLM call runs.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import structlog
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.enums import CompletionReason, MessageType, SessionStatus, Stage
from app.core.errors import (
    AppValidationError,
    ConflictError,
    NoEvaluationsError,
    NotFoundError,
    PayloadTooLargeError,
)
from app.db.models import Evaluation, Question, Session, Turn
from app.db.repositories import (
    EvaluationRepository,
    QuestionRepository,
    RoleProfileRepository,
    SessionRepository,
    TurnRepository,
)
from app.evaluation.evaluator import EvaluationEngine, EvaluationResult
from app.evaluation.grounding import normalize
from app.interview.context import build_evaluator_context, build_interviewer_context
from app.interview.interviewer import InterviewerEngine
from app.interview.state import (
    ActionKind,
    Decision,
    FollowUpMode,
    InterviewState,
    SessionConfig,
    decide_next_action,
    max_total_turns,
)

logger = structlog.get_logger("orchestrator")


@dataclass(frozen=True)
class AnswerSubmission:
    turn_id: uuid.UUID
    candidate_text: str
    input_mode: str = "text"
    stt_provider: str | None = None
    transcript_confidence: float | None = None
    answer_duration_ms: int | None = None


@dataclass
class TurnView:
    turn: Turn
    question_number: int | None
    total_questions: int

    def as_open_turn(self) -> dict[str, Any]:
        t = self.turn
        return {
            "turn_id": str(t.id),
            "turn_no": t.turn_no,
            "message": t.interviewer_text,
            "message_type": t.message_type,
            "stage": t.stage,
            "question_number": self.question_number,
            "total_questions": self.total_questions,
            "is_follow_up": t.is_follow_up,
        }


@dataclass
class AnswerOutcome:
    answered_turn_id: uuid.UUID
    next_turn: TurnView
    status: str
    evaluation: dict[str, Any] | None


def evaluation_values(
    result: EvaluationResult, turn: Turn, session_id: uuid.UUID, question_id: uuid.UUID
) -> dict[str, Any]:
    ev = result.evaluation
    return {
        "turn_id": turn.id,
        "session_id": session_id,
        "question_id": question_id,
        "rubric_version": result.rubric_version,
        "prompt_version_id": result.prompt_version_id,
        "evaluator_variant": result.variant,
        "score": ev.score,
        "communication_score": ev.communication_score,
        "score_rationale": ev.score_rationale,
        "evidence": ev.evidence,
        "strengths": ev.strengths,
        "gaps": ev.gaps,
        "suggested_improvement": ev.suggested_improvement,
        "follow_up_needed": ev.follow_up_needed,
        "follow_up_reason": ev.follow_up_reason,
        "follow_up_focus": ev.follow_up_focus,
        "flags": ev.flags,
        "total_evidence_count": result.total_evidence_count,
        "unsupported_evidence_count": result.unsupported_evidence_count,
    }


def evaluation_public(ev: Evaluation) -> dict[str, Any]:
    return {
        "score": ev.score,
        "communication_score": ev.communication_score,
        "score_rationale": ev.score_rationale,
        "evidence": ev.evidence,
        "strengths": ev.strengths,
        "gaps": ev.gaps,
        "suggested_improvement": ev.suggested_improvement,
        "follow_up_needed": ev.follow_up_needed,
        "flags": ev.flags,
        "evaluator_variant": ev.evaluator_variant,
        "unsupported_evidence_count": ev.unsupported_evidence_count,
        "total_evidence_count": ev.total_evidence_count,
    }


@dataclass(frozen=True)
class _PlanItem:
    follow_up_allowed: bool
    max_follow_ups: int


class Orchestrator:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        interviewer: InterviewerEngine,
        evaluator: EvaluationEngine,
    ) -> None:
        self.sm = sessionmaker
        self.interviewer = interviewer
        self.evaluator = evaluator

    # ------------------------------------------------------------- helpers

    async def _load_session(
        self, db: AsyncSession, session_id: uuid.UUID, user_id: uuid.UUID, lock: bool = False
    ) -> Session:
        sess = await SessionRepository.get_for_user(db, session_id, user_id, for_update=lock)
        if sess is None:
            raise NotFoundError("Session not found")
        return sess

    async def _view(self, db: AsyncSession, turn: Turn) -> TurnView:
        questions = await QuestionRepository.list_for_session(db, turn.session_id)
        seq = {q.id: q.sequence_no for q in questions}
        number = seq.get(turn.question_id) if turn.question_id else None
        return TurnView(turn, number, len(questions))

    async def open_turn_view(self, db: AsyncSession, session_id: uuid.UUID) -> TurnView | None:
        turn = await TurnRepository.get_open(db, session_id)
        return await self._view(db, turn) if turn else None

    async def _role_context(
        self, db: AsyncSession, sess: Session
    ) -> tuple[str, list[dict[str, Any]]]:
        profile = await RoleProfileRepository.get(db, sess.id)
        if profile is None:
            return sess.role, []
        return profile.title, list(profile.competencies)

    # ---------------------------------------------------------------- start

    async def start_interview(self, session_id: uuid.UUID, user_id: uuid.UUID) -> TurnView:
        async with self.sm() as db:
            sess = await self._load_session(db, session_id, user_id)
            if sess.status == SessionStatus.IN_PROGRESS:
                existing = await TurnRepository.get_by_turn_no(db, session_id, 1)
                if existing is not None:  # retried /start: idempotent
                    return await self._view(db, existing)
            if sess.status != SessionStatus.READY:
                raise ConflictError(
                    message="The interview can only be started when the session is ready"
                )
            questions = await QuestionRepository.list_for_session(db, session_id)
            if not questions:
                raise ConflictError(message="The session has no interview plan")
            q1 = questions[0]
            cfg = SessionConfig.from_dict(sess.config)
            role_title, competencies = await self._role_context(db, sess)
            ctx = build_interviewer_context(
                session=sess,
                role_title=role_title,
                competencies=competencies,
                question=q1,
                total_questions=len(questions),
                answered_turns=[],
                voice_mode=cfg.voice_enabled,
            )

        msg = await self.interviewer.generate_message(
            ctx, MessageType.OPENING, session_id=session_id
        )

        async with self.sm() as db, db.begin():
            sess = await self._load_session(db, session_id, user_id, lock=True)
            existing = await TurnRepository.get_by_turn_no(db, session_id, 1)
            if existing is not None:
                return await self._view(db, existing)
            if sess.status != SessionStatus.READY:
                raise ConflictError(message="The session is no longer ready to start")
            turn = await TurnRepository.create(
                db,
                session_id=session_id,
                turn_no=1,
                question_id=q1.id,
                stage=Stage.WARMUP.value,
                message_type=MessageType.OPENING.value,
                interviewer_text=msg.text,
                interviewer_prompt_version_id=msg.prompt_version_id,
                interviewer_latency_ms=msg.latency_ms,
            )
            sess.status = SessionStatus.IN_PROGRESS.value
            sess.started_at = datetime.now(UTC)
            sess.question_index = 1
            sess.current_stage = q1.stage
            sess.current_competency = q1.competency
            sess.follow_up_count = 0
            sess.turn_count = 1
            view = TurnView(turn, 1, len(questions))
        logger.info("interview_started", session_id=str(session_id))
        return view

    # ------------------------------------------------------- process answer

    async def process_answer(
        self, session_id: uuid.UUID, user_id: uuid.UUID, submit: AnswerSubmission
    ) -> AnswerOutcome:
        # ---- Phase A: persist the answer (TX1)
        async with self.sm() as db, db.begin():
            sess = await self._load_session(db, session_id, user_id, lock=True)
            turn = await TurnRepository.get_in_session(db, session_id, submit.turn_id)
            if turn is None:
                raise NotFoundError("Turn not found")
            if turn.message_type == MessageType.CLOSING:
                raise ConflictError(message="The closing message cannot be answered")
            if turn.candidate_text is None:
                if sess.status != SessionStatus.IN_PROGRESS:
                    raise ConflictError(message="The interview is not in progress")
                open_turn = await TurnRepository.get_open(db, session_id)
                if open_turn is None or open_turn.id != turn.id:
                    raise ConflictError(
                        message="This turn is no longer open.",
                        details={"open_turn_id": str(open_turn.id) if open_turn else None},
                    )
                if not submit.candidate_text.strip():
                    raise AppValidationError("Answer must not be empty")
                if len(submit.candidate_text) > settings.MAX_ANSWER_CHARS:
                    raise PayloadTooLargeError(
                        f"Answer exceeds {settings.MAX_ANSWER_CHARS} characters"
                    )
                turn.candidate_text = submit.candidate_text
                turn.input_mode = submit.input_mode
                turn.stt_provider = submit.stt_provider
                turn.transcript_confidence = submit.transcript_confidence
                turn.answer_duration_ms = submit.answer_duration_ms
                turn.answered_at = datetime.now(UTC)
                logger.info(
                    "answer_received",
                    session_id=str(session_id),
                    turn_no=turn.turn_no,
                    chars=len(submit.candidate_text),
                    mode=submit.input_mode,
                )
            elif normalize(turn.candidate_text) != normalize(submit.candidate_text):
                raise ConflictError(
                    message="This turn was already answered with different text.",
                    details={"turn_id": str(turn.id)},
                )
            answered_turn_id = turn.id
            answered_turn_no = turn.turn_no
            question_id = turn.question_id
            variant = SessionConfig.from_dict(sess.config).evaluator_variant

        if question_id is None:
            raise ConflictError(message="This turn has no associated question")

        # ---- Phase B: evaluation (LLM call outside any lock)
        async with self.sm() as db:
            ev_row = await EvaluationRepository.get_for_turn(db, answered_turn_id, variant)
            if ev_row is None:
                sess = await self._load_session(db, session_id, user_id)
                question = await QuestionRepository.get(db, question_id)
                assert question is not None
                thread = await TurnRepository.list_for_question(db, question_id, answered_turn_no)
                role_title, competencies = await self._role_context(db, sess)
                ev_ctx = build_evaluator_context(
                    session=sess,
                    role_title=role_title,
                    competencies=competencies,
                    question=question,
                    thread=thread,
                )
                answered_turn = thread[-1]
        if ev_row is None:
            result = await self.evaluator.evaluate(
                ev_ctx, variant, session_id=session_id, turn_id=answered_turn_id
            )
            async with self.sm() as db, db.begin():
                await EvaluationRepository.insert_ignore_conflict(
                    db, evaluation_values(result, answered_turn, session_id, question_id)
                )
            async with self.sm() as db:
                ev_row = await EvaluationRepository.get_for_turn(db, answered_turn_id, variant)
            assert ev_row is not None

        # ---- Phase C: decide + generate the next turn
        async with self.sm() as db:
            existing_next = await TurnRepository.get_by_turn_no(
                db, session_id, answered_turn_no + 1
            )
            if existing_next is not None:
                sess = await self._load_session(db, session_id, user_id)
                return AnswerOutcome(
                    answered_turn_id,
                    await self._view(db, existing_next),
                    sess.status,
                    self._live(sess, ev_row),
                )
            sess = await self._load_session(db, session_id, user_id)
            if sess.status != SessionStatus.IN_PROGRESS:
                raise ConflictError(message="The interview is not in progress")
            questions = await QuestionRepository.list_for_session(db, session_id)
            question = next(q for q in questions if q.id == question_id)
            thread = await TurnRepository.list_for_question(db, question_id)
            cfg = SessionConfig.from_dict(sess.config)
            state = self._build_state(sess, cfg, questions, thread)
            decision = decide_next_action(
                state,
                _PlanItem(question.follow_up_allowed, question.max_follow_ups),
                ev_row,
            )
            logger.info(
                "decision_made",
                session_id=str(session_id),
                kind=decision.kind.value,
                mode=decision.mode.value if decision.mode else None,
                reason=decision.reason,
            )
            target, message_type = self._target(decision, question, questions, state)
            answered = await TurnRepository.last_answered(db, session_id, 6)
            role_title, competencies = await self._role_context(db, sess)
            ctx = build_interviewer_context(
                session=sess,
                role_title=role_title,
                competencies=competencies,
                question=target,
                total_questions=len(questions),
                answered_turns=answered,
                voice_mode=cfg.voice_enabled,
            )

        msg = await self.interviewer.generate_message(
            ctx, message_type, decision.mode, decision.focus, session_id=session_id
        )

        try:
            async with self.sm() as db, db.begin():
                sess = await self._load_session(db, session_id, user_id, lock=True)
                dup = await TurnRepository.get_by_turn_no(db, session_id, answered_turn_no + 1)
                if dup is None:
                    if sess.status != SessionStatus.IN_PROGRESS:
                        raise ConflictError(message="The interview is not in progress")
                    new_turn = await self._insert_next(
                        db,
                        sess,
                        decision,
                        target,
                        question,
                        answered_turn_id,
                        answered_turn_no + 1,
                        msg.text,
                        msg.prompt_version_id,
                        msg.latency_ms,
                    )
                else:
                    new_turn = dup
        except IntegrityError:
            async with self.sm() as db:
                new_turn = await TurnRepository.get_by_turn_no(db, session_id, answered_turn_no + 1)  # type: ignore[assignment]
                if new_turn is None:
                    raise
        async with self.sm() as db:
            sess = await self._load_session(db, session_id, user_id)
            view = await self._view(db, new_turn)
        if sess.status == SessionStatus.COMPLETED:
            logger.info(
                "interview_completed", session_id=str(session_id), reason=sess.completion_reason
            )
        return AnswerOutcome(answered_turn_id, view, sess.status, self._live(sess, ev_row))

    @staticmethod
    def _live(sess: Session, ev: Evaluation) -> dict[str, Any] | None:
        if SessionConfig.from_dict(sess.config).show_live_feedback:
            return evaluation_public(ev)
        return None

    @staticmethod
    def _build_state(
        sess: Session, cfg: SessionConfig, questions: list[Question], thread: list[Turn]
    ) -> InterviewState:
        follow_up_turns = sum(1 for t in thread if t.is_follow_up)
        return InterviewState(
            status=SessionStatus(sess.status),
            current_stage=Stage(sess.current_stage) if sess.current_stage else None,
            question_index=sess.question_index,
            total_questions=len(questions),
            current_competency=sess.current_competency,
            follow_up_count=sess.follow_up_count,
            total_follow_ups=sess.total_follow_ups,
            rephrase_count=max(0, follow_up_turns - sess.follow_up_count),
            turn_count=sess.turn_count,
            max_total_turns=max_total_turns(cfg, len(questions)),
            config=cfg,
        )

    @staticmethod
    def _target(
        decision: Decision,
        question: Question,
        questions: list[Question],
        state: InterviewState,
    ) -> tuple[Question | None, MessageType]:
        if decision.kind == ActionKind.ADVANCE:
            nxt = next(q for q in questions if q.sequence_no == state.question_index + 1)
            return nxt, MessageType.QUESTION
        if decision.kind == ActionKind.FOLLOW_UP:
            return question, MessageType.FOLLOW_UP
        return None, MessageType.CLOSING

    @staticmethod
    async def _insert_next(
        db: AsyncSession,
        sess: Session,
        decision: Decision,
        target: Question | None,
        question: Question,
        parent_turn_id: uuid.UUID,
        turn_no: int,
        text: str,
        prompt_version_id: int | None,
        latency_ms: int,
    ) -> Turn:
        common = {
            "session_id": sess.id,
            "turn_no": turn_no,
            "interviewer_text": text,
            "interviewer_prompt_version_id": prompt_version_id,
            "interviewer_latency_ms": latency_ms,
        }
        if decision.kind == ActionKind.ADVANCE:
            assert target is not None
            turn = await TurnRepository.create(
                db,
                **common,
                question_id=target.id,
                stage=target.stage,
                message_type=MessageType.QUESTION.value,
                is_follow_up=False,
                follow_up_index=0,
            )
            sess.question_index += 1
            sess.current_stage = target.stage
            sess.current_competency = target.competency
            sess.follow_up_count = 0
        elif decision.kind == ActionKind.FOLLOW_UP:
            turn = await TurnRepository.create(
                db,
                **common,
                question_id=question.id,
                stage=question.stage,
                message_type=MessageType.FOLLOW_UP.value,
                is_follow_up=True,
                follow_up_index=sess.follow_up_count + 1,
                parent_turn_id=parent_turn_id,
            )
            if decision.mode != FollowUpMode.REPHRASE:
                sess.follow_up_count += 1
                sess.total_follow_ups += 1
        else:
            turn = await TurnRepository.create(
                db,
                **common,
                question_id=None,
                stage=Stage.CLOSING.value,
                message_type=MessageType.CLOSING.value,
            )
            sess.current_stage = Stage.CLOSING.value
            sess.status = SessionStatus.COMPLETED.value
            sess.completion_reason = (
                CompletionReason.TURN_CAP.value
                if decision.reason == "turn_cap"
                else CompletionReason.FINISHED.value
            )
            sess.ended_at = datetime.now(UTC)
        sess.turn_count += 1
        return turn

    # ------------------------------------------------------------ end early

    async def end_interview(self, session_id: uuid.UUID, user_id: uuid.UUID) -> TurnView:
        async with self.sm() as db:
            sess = await self._load_session(db, session_id, user_id)
            if sess.status != SessionStatus.IN_PROGRESS:
                raise ConflictError(message="Only an in-progress interview can be completed")
            if await EvaluationRepository.count_for_session(db, session_id) == 0:
                raise NoEvaluationsError(
                    "No answers have been evaluated yet; abandon the session instead"
                )
            questions = await QuestionRepository.list_for_session(db, session_id)
            answered = await TurnRepository.last_answered(db, session_id, 6)
            role_title, competencies = await self._role_context(db, sess)
            cfg = SessionConfig.from_dict(sess.config)
            ctx = build_interviewer_context(
                session=sess,
                role_title=role_title,
                competencies=competencies,
                question=None,
                total_questions=len(questions),
                answered_turns=answered,
                voice_mode=cfg.voice_enabled,
            )

        msg = await self.interviewer.generate_message(
            ctx, MessageType.CLOSING, session_id=session_id
        )

        async with self.sm() as db, db.begin():
            sess = await self._load_session(db, session_id, user_id, lock=True)
            if sess.status != SessionStatus.IN_PROGRESS:
                raise ConflictError(message="Only an in-progress interview can be completed")
            turns = await TurnRepository.list_for_session(db, session_id)
            turn = await TurnRepository.create(
                db,
                session_id=session_id,
                turn_no=(turns[-1].turn_no if turns else 0) + 1,
                question_id=None,
                stage=Stage.CLOSING.value,
                message_type=MessageType.CLOSING.value,
                interviewer_text=msg.text,
                interviewer_prompt_version_id=msg.prompt_version_id,
                interviewer_latency_ms=msg.latency_ms,
            )
            sess.status = SessionStatus.COMPLETED.value
            sess.completion_reason = CompletionReason.USER_ENDED.value
            sess.current_stage = Stage.CLOSING.value
            sess.ended_at = datetime.now(UTC)
            sess.turn_count += 1
            view = TurnView(turn, None, len(questions))
        logger.info("interview_completed", session_id=str(session_id), reason="user_ended")
        return view
