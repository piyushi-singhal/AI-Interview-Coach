"""/sessions endpoints: CRUD, setup pipeline, start and status (Spec §10.2, §10.3)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status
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
    AnalyzeRoleIn,
    BlueprintIn,
    OpenTurnOut,
    SessionCreate,
    SessionList,
    SessionOut,
    SessionState,
    StatusPatch,
)
from app.core.config import settings
from app.core.enums import AppEnv, SessionStatus
from app.core.errors import ConflictError, NotFoundError, PayloadTooLargeError, RateLimitedError
from app.db.models import Session, User
from app.db.repositories import (
    CandidateProfileRepository,
    QuestionRepository,
    ReportRepository,
    SessionRepository,
    TurnRepository,
)
from app.interview.orchestrator import TurnView
from app.interview.setup import JD_CONFIG_KEY
from app.interview.state import SessionConfig

router = APIRouter(prefix="/sessions", tags=["sessions"])


def _iso(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def public_config(config: dict[str, Any]) -> dict[str, Any]:
    resolved = SessionConfig.from_dict(config).__dict__.copy()
    resolved.pop("follow_up_score_ceiling", None)
    return resolved


async def session_out(db: AsyncSession, sess: Session) -> SessionOut:
    questions = await QuestionRepository.list_for_session(db, sess.id)
    open_turn = await TurnRepository.get_open(db, sess.id)
    report = await ReportRepository.get(db, sess.id)
    open_out = None
    if open_turn is not None:
        seq = {q.id: q.sequence_no for q in questions}
        view = TurnView(
            open_turn,
            seq.get(open_turn.question_id) if open_turn.question_id else None,
            len(questions),
        )
        open_out = OpenTurnOut.model_validate(view.as_open_turn())
    return SessionOut(
        id=str(sess.id),
        role=sess.role,
        experience_level=sess.experience_level,  # type: ignore[arg-type]
        interview_type=sess.interview_type,  # type: ignore[arg-type]
        difficulty=sess.difficulty,  # type: ignore[arg-type]
        status=sess.status,  # type: ignore[arg-type]
        completion_reason=sess.completion_reason,  # type: ignore[arg-type]
        config=public_config(sess.config),
        state=SessionState(
            current_stage=sess.current_stage,  # type: ignore[arg-type]
            question_index=sess.question_index,
            total_questions=len(questions),
            follow_up_count=sess.follow_up_count,
            total_follow_ups=sess.total_follow_ups,
            turn_count=sess.turn_count,
        ),
        open_turn=open_out,
        has_report=report is not None,
        overall_score=float(report.overall_score) if report is not None else None,
        created_at=sess.created_at.isoformat(),
        started_at=_iso(sess.started_at),
        ended_at=_iso(sess.ended_at),
    )


@router.post("", status_code=status.HTTP_201_CREATED, response_model=SessionOut)
async def create_session(
    body: SessionCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SessionOut:
    if body.jd_text is not None and len(body.jd_text) > settings.MAX_JD_CHARS:
        raise PayloadTooLargeError(f"Job description exceeds {settings.MAX_JD_CHARS} characters")
    if (
        await SessionRepository.count_today_for_user(db, user.id)
        >= settings.MAX_SESSIONS_PER_USER_PER_DAY
    ):
        raise RateLimitedError(
            f"Daily limit of {settings.MAX_SESSIONS_PER_USER_PER_DAY} sessions reached. Try again tomorrow."
        )
    if body.config.candidate_profile_id is not None:
        profile_id = parse_uuid(body.config.candidate_profile_id, "Profile")
        if await CandidateProfileRepository.get_for_user(db, profile_id, user.id) is None:
            raise NotFoundError("Profile not found")
    config = body.config.model_dump()
    config["evaluator_variant"] = (
        config["evaluator_variant"] or settings.DEFAULT_EVALUATOR_VARIANT.value
    )
    config["follow_up_score_ceiling"] = settings.FOLLOW_UP_SCORE_CEILING
    if body.jd_text and body.jd_text.strip():
        config[JD_CONFIG_KEY] = body.jd_text  # removed once analyze-role copies it to role_profiles
    sess = await SessionRepository.create(
        db,
        user_id=user.id,
        role=body.role,
        experience_level=body.experience_level.value,
        interview_type=body.interview_type.value,
        difficulty=body.difficulty.value,
        config=config,
    )
    return await session_out(db, sess)


@router.get("", response_model=SessionList)
async def list_sessions(
    status_filter: SessionStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SessionList:
    items, total = await SessionRepository.list_for_user(
        db, user.id, status_filter.value if status_filter else None, limit, offset
    )
    return SessionList(items=[await session_out(db, s) for s in items], total=total)


@router.get("/{session_id}", response_model=SessionOut)
async def get_session(
    sess: Session = Depends(get_session_for_user), db: AsyncSession = Depends(get_db)
) -> SessionOut:
    return await session_out(db, sess)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    sess: Session = Depends(get_session_for_user),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await SessionRepository.delete(db, sess.id, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{session_id}/status", response_model=SessionOut)
async def patch_status(
    body: StatusPatch,
    session_id: str,
    user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> SessionOut:
    sid = parse_uuid(session_id, "Session")
    if body.status == "completed":
        await container.orchestrator.end_interview(sid, user.id)
    else:
        async with container.sessionmaker() as db, db.begin():
            sess = await SessionRepository.get_for_user(db, sid, user.id, for_update=True)
            if sess is None:
                raise NotFoundError("Session not found")
            if sess.status not in (
                SessionStatus.DRAFT,
                SessionStatus.READY,
                SessionStatus.IN_PROGRESS,
            ):
                raise ConflictError(message=f"Cannot abandon a session that is {sess.status}")
            sess.status = SessionStatus.ABANDONED.value
            sess.ended_at = datetime.now(UTC)
    async with container.sessionmaker() as db:
        sess = await SessionRepository.get_for_user(db, sid, user.id)
        assert sess is not None
        return await session_out(db, sess)


@router.post("/{session_id}/analyze-role")
async def analyze_role(
    session_id: str,
    body: AnalyzeRoleIn | None = None,
    user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> dict[str, Any]:
    profile = await container.setup.analyze_role(
        parse_uuid(session_id, "Session"), user.id, body.jd_text if body else None
    )
    return profile.model_dump(mode="json")


@router.post("/{session_id}/blueprint")
async def blueprint(
    session_id: str,
    body: BlueprintIn | None = None,
    debug: bool = False,
    user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> dict[str, Any]:
    return await container.setup.build_blueprint(
        parse_uuid(session_id, "Session"),
        user.id,
        body.num_questions if body else None,
        debug=debug and settings.APP_ENV == AppEnv.DEVELOPMENT,
    )


@router.post("/{session_id}/start", status_code=status.HTTP_201_CREATED, response_model=OpenTurnOut)
async def start(
    session_id: str,
    user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> OpenTurnOut:
    view = await container.orchestrator.start_interview(parse_uuid(session_id, "Session"), user.id)
    return OpenTurnOut.model_validate(view.as_open_turn())
