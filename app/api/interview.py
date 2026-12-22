"""/sessions/{id}/turns endpoints (Spec §10.4)."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    Container,
    get_container,
    get_current_user,
    get_db,
    get_session_for_user,
    parse_uuid,
)
from app.api.schemas import (
    OpenTurnOut,
    TurnList,
    TurnOut,
    TurnResponse,
    TurnResponseSession,
    TurnSubmit,
)
from app.core.enums import SessionStatus
from app.db.models import Session, User
from app.db.repositories import EvaluationRepository, QuestionRepository, TurnRepository
from app.interview.orchestrator import AnswerSubmission, evaluation_public
from app.interview.state import SessionConfig

router = APIRouter(prefix="/sessions/{session_id}/turns", tags=["interview"])


@router.post("", response_model=TurnResponse)
async def submit_turn(
    session_id: str,
    body: TurnSubmit,
    user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> TurnResponse:
    outcome = await container.orchestrator.process_answer(
        parse_uuid(session_id, "Session"),
        user.id,
        AnswerSubmission(
            turn_id=parse_uuid(body.turn_id, "Turn"),
            candidate_text=body.candidate_text,
            input_mode=body.input_mode.value,
            stt_provider=body.stt_provider,
            transcript_confidence=body.transcript_confidence,
            answer_duration_ms=body.answer_duration_ms,
        ),
    )
    return TurnResponse(
        answered_turn_id=str(outcome.answered_turn_id),
        next=OpenTurnOut.model_validate(outcome.next_turn.as_open_turn()),
        session=TurnResponseSession(
            status=outcome.status,  # type: ignore[arg-type]
            completed=outcome.status == SessionStatus.COMPLETED,
        ),
        evaluation=outcome.evaluation,
    )


@router.get("", response_model=TurnList)
async def list_turns(
    sess: Session = Depends(get_session_for_user), db: AsyncSession = Depends(get_db)
) -> TurnList:
    cfg = SessionConfig.from_dict(sess.config)
    reveal = (
        sess.status in (SessionStatus.COMPLETED, SessionStatus.ABANDONED) or cfg.show_live_feedback
    )
    turns = await TurnRepository.list_for_session(db, sess.id)
    questions = await QuestionRepository.list_for_session(db, sess.id)
    seq = {q.id: q.sequence_no for q in questions}
    items = []
    for t in turns:
        evaluation = None
        if reveal and t.candidate_text is not None:
            ev = await EvaluationRepository.get_for_turn(db, t.id, cfg.evaluator_variant)
            evaluation = evaluation_public(ev) if ev is not None else None
        items.append(
            TurnOut(
                turn_id=str(t.id),
                turn_no=t.turn_no,
                stage=t.stage,  # type: ignore[arg-type]
                message_type=t.message_type,  # type: ignore[arg-type]
                is_follow_up=t.is_follow_up,
                question_number=seq.get(t.question_id) if t.question_id else None,
                interviewer_text=t.interviewer_text,
                candidate_text=t.candidate_text,
                input_mode=t.input_mode,  # type: ignore[arg-type]
                stt_provider=t.stt_provider,
                evaluation=evaluation,
            )
        )
    return TurnList(items=items)
