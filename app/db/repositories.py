"""Data-access functions grouped by aggregate. No business rules here (Spec §8.5)."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    CandidateProfileRecord,
    Evaluation,
    EvaluationRun,
    EvaluationRunCase,
    LLMCall,
    PromptVersion,
    Question,
    Report,
    RoleProfile,
    Session,
    Turn,
    User,
)


def _start_of_today() -> datetime:
    now = datetime.now(UTC)
    return datetime(now.year, now.month, now.day, tzinfo=UTC)


class UserRepository:
    @staticmethod
    async def get_by_id(session: AsyncSession, user_id: uuid.UUID) -> User | None:
        return await session.get(User, user_id)

    @staticmethod
    async def get_by_email(session: AsyncSession, email: str) -> User | None:
        stmt = select(User).where(func.lower(User.email) == email.lower().strip())
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def create(session: AsyncSession, name: str, email: str, password_hash: str) -> User:
        user = User(name=name.strip(), email=email.lower().strip(), password_hash=password_hash)
        session.add(user)
        await session.flush()
        await session.refresh(user)
        return user

    @staticmethod
    async def update_last_login(session: AsyncSession, user_id: uuid.UUID) -> None:
        await session.execute(
            update(User).where(User.id == user_id).values(last_login_at=datetime.now(UTC))
        )

    @staticmethod
    async def delete(session: AsyncSession, user_id: uuid.UUID) -> bool:
        result = await session.execute(delete(User).where(User.id == user_id))
        return (getattr(result, "rowcount", 0) or 0) > 0


class SessionRepository:
    @staticmethod
    async def create(
        session: AsyncSession,
        user_id: uuid.UUID,
        role: str,
        experience_level: str,
        interview_type: str,
        difficulty: str,
        config: dict[str, Any],
    ) -> Session:
        sess = Session(
            user_id=user_id,
            role=role.strip(),
            experience_level=experience_level,
            interview_type=interview_type,
            difficulty=difficulty,
            status="draft",
            config=config,
            current_stage=None,
            question_index=0,
            follow_up_count=0,
            total_follow_ups=0,
            turn_count=0,
        )
        session.add(sess)
        await session.flush()
        await session.refresh(sess)
        return sess

    @staticmethod
    async def get_for_user(
        session: AsyncSession,
        session_id: uuid.UUID,
        user_id: uuid.UUID,
        for_update: bool = False,
    ) -> Session | None:
        stmt = select(Session).where(Session.id == session_id, Session.user_id == user_id)
        if for_update:
            stmt = stmt.with_for_update()
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def get_by_id(
        session: AsyncSession, session_id: uuid.UUID, for_update: bool = False
    ) -> Session | None:
        stmt = select(Session).where(Session.id == session_id)
        if for_update:
            stmt = stmt.with_for_update()
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def list_for_user(
        session: AsyncSession,
        user_id: uuid.UUID,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Session], int]:
        filters: list[Any] = [Session.user_id == user_id]
        if status:
            filters.append(Session.status == status)
        total = (
            await session.execute(select(func.count(Session.id)).where(*filters))
        ).scalar() or 0
        stmt = (
            select(Session)
            .where(*filters)
            .order_by(Session.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list((await session.execute(stmt)).scalars().all()), int(total)

    @staticmethod
    async def count_today_for_user(session: AsyncSession, user_id: uuid.UUID) -> int:
        stmt = select(func.count(Session.id)).where(
            Session.user_id == user_id, Session.created_at >= _start_of_today()
        )
        return int((await session.execute(stmt)).scalar() or 0)

    @staticmethod
    async def delete(session: AsyncSession, session_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        result = await session.execute(
            delete(Session).where(Session.id == session_id, Session.user_id == user_id)
        )
        return (getattr(result, "rowcount", 0) or 0) > 0

    @staticmethod
    async def has_report(session: AsyncSession, session_id: uuid.UUID) -> bool:
        stmt = select(func.count(Report.id)).where(Report.session_id == session_id)
        return bool((await session.execute(stmt)).scalar())

    @staticmethod
    async def report_session_ids(
        session: AsyncSession, session_ids: list[uuid.UUID]
    ) -> set[uuid.UUID]:
        if not session_ids:
            return set()
        stmt = select(Report.session_id).where(Report.session_id.in_(session_ids))
        return set((await session.execute(stmt)).scalars().all())


class RoleProfileRepository:
    @staticmethod
    async def get(session: AsyncSession, session_id: uuid.UUID) -> RoleProfile | None:
        return await session.get(RoleProfile, session_id)

    @staticmethod
    async def upsert(session: AsyncSession, session_id: uuid.UUID, **values: Any) -> RoleProfile:
        existing = await session.get(RoleProfile, session_id)
        if existing is None:
            existing = RoleProfile(session_id=session_id, **values)
            session.add(existing)
        else:
            for key, value in values.items():
                setattr(existing, key, value)
        await session.flush()
        return existing


class CandidateProfileRepository:
    @staticmethod
    async def create(session: AsyncSession, **values: Any) -> CandidateProfileRecord:
        record = CandidateProfileRecord(**values)
        session.add(record)
        await session.flush()
        return record

    @staticmethod
    async def get_for_user(
        session: AsyncSession,
        profile_id: uuid.UUID,
        user_id: uuid.UUID,
        for_update: bool = False,
    ) -> CandidateProfileRecord | None:
        stmt = select(CandidateProfileRecord).where(
            CandidateProfileRecord.id == profile_id, CandidateProfileRecord.user_id == user_id
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def get_by_source(
        session: AsyncSession, user_id: uuid.UUID, sha: str
    ) -> CandidateProfileRecord | None:
        stmt = select(CandidateProfileRecord).where(
            CandidateProfileRecord.user_id == user_id, CandidateProfileRecord.source_sha256 == sha
        )
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def list_for_user(
        session: AsyncSession, user_id: uuid.UUID
    ) -> list[CandidateProfileRecord]:
        stmt = (
            select(CandidateProfileRecord)
            .where(CandidateProfileRecord.user_id == user_id)
            .order_by(CandidateProfileRecord.created_at.desc())
        )
        return list((await session.execute(stmt)).scalars().all())

    @staticmethod
    async def delete_for_user(
        session: AsyncSession, profile_id: uuid.UUID, user_id: uuid.UUID
    ) -> bool:
        stmt = delete(CandidateProfileRecord).where(
            CandidateProfileRecord.id == profile_id, CandidateProfileRecord.user_id == user_id
        )
        result = await session.execute(stmt)
        return (getattr(result, "rowcount", 0) or 0) > 0


class QuestionRepository:
    @staticmethod
    async def list_for_session(session: AsyncSession, session_id: uuid.UUID) -> list[Question]:
        stmt = (
            select(Question).where(Question.session_id == session_id).order_by(Question.sequence_no)
        )
        return list((await session.execute(stmt)).scalars().all())

    @staticmethod
    async def get_by_sequence(
        session: AsyncSession, session_id: uuid.UUID, sequence_no: int
    ) -> Question | None:
        stmt = select(Question).where(
            Question.session_id == session_id, Question.sequence_no == sequence_no
        )
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def get(session: AsyncSession, question_id: uuid.UUID) -> Question | None:
        return await session.get(Question, question_id)

    @staticmethod
    async def delete_for_session(session: AsyncSession, session_id: uuid.UUID) -> None:
        await session.execute(delete(Question).where(Question.session_id == session_id))

    @staticmethod
    async def bulk_create(session: AsyncSession, rows: list[dict[str, Any]]) -> list[Question]:
        questions = [Question(**row) for row in rows]
        session.add_all(questions)
        await session.flush()
        return questions


class TurnRepository:
    @staticmethod
    async def create(session: AsyncSession, **values: Any) -> Turn:
        turn = Turn(**values)
        session.add(turn)
        await session.flush()
        await session.refresh(turn)
        return turn

    @staticmethod
    async def get(session: AsyncSession, turn_id: uuid.UUID) -> Turn | None:
        return await session.get(Turn, turn_id)

    @staticmethod
    async def get_in_session(
        session: AsyncSession, session_id: uuid.UUID, turn_id: uuid.UUID
    ) -> Turn | None:
        stmt = select(Turn).where(Turn.id == turn_id, Turn.session_id == session_id)
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def get_by_turn_no(
        session: AsyncSession, session_id: uuid.UUID, turn_no: int
    ) -> Turn | None:
        stmt = select(Turn).where(Turn.session_id == session_id, Turn.turn_no == turn_no)
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def get_open(session: AsyncSession, session_id: uuid.UUID) -> Turn | None:
        stmt = (
            select(Turn)
            .where(
                Turn.session_id == session_id,
                Turn.candidate_text.is_(None),
                Turn.message_type != "closing",
            )
            .order_by(Turn.turn_no.desc())
        )
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def list_for_session(session: AsyncSession, session_id: uuid.UUID) -> list[Turn]:
        stmt = select(Turn).where(Turn.session_id == session_id).order_by(Turn.turn_no)
        return list((await session.execute(stmt)).scalars().all())

    @staticmethod
    async def list_for_question(
        session: AsyncSession, question_id: uuid.UUID, up_to_turn_no: int | None = None
    ) -> list[Turn]:
        stmt = select(Turn).where(Turn.question_id == question_id)
        if up_to_turn_no is not None:
            stmt = stmt.where(Turn.turn_no <= up_to_turn_no)
        return list((await session.execute(stmt.order_by(Turn.turn_no))).scalars().all())

    @staticmethod
    async def last_answered(session: AsyncSession, session_id: uuid.UUID, limit: int) -> list[Turn]:
        stmt = (
            select(Turn)
            .where(Turn.session_id == session_id, Turn.candidate_text.is_not(None))
            .order_by(Turn.turn_no.desc())
            .limit(limit)
        )
        return list(reversed((await session.execute(stmt)).scalars().all()))


class EvaluationRepository:
    @staticmethod
    async def get_for_turn(
        session: AsyncSession, turn_id: uuid.UUID, variant: str | None = None
    ) -> Evaluation | None:
        stmt = select(Evaluation).where(Evaluation.turn_id == turn_id)
        if variant is not None:
            stmt = stmt.where(Evaluation.evaluator_variant == variant)
        stmt = stmt.order_by(Evaluation.created_at.desc())
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def get_for_turn_prompt(
        session: AsyncSession, turn_id: uuid.UUID, prompt_version_id: int
    ) -> Evaluation | None:
        stmt = select(Evaluation).where(
            Evaluation.turn_id == turn_id, Evaluation.prompt_version_id == prompt_version_id
        )
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def insert_ignore_conflict(session: AsyncSession, values: dict[str, Any]) -> None:
        stmt = (
            pg_insert(Evaluation)
            .values(id=uuid.uuid4(), **values)
            .on_conflict_do_nothing(index_elements=["turn_id", "prompt_version_id"])
        )
        await session.execute(stmt)

    @staticmethod
    async def upsert(session: AsyncSession, values: dict[str, Any]) -> None:
        update_cols = {k: v for k, v in values.items() if k not in ("turn_id", "prompt_version_id")}
        stmt = (
            pg_insert(Evaluation)
            .values(id=uuid.uuid4(), **values)
            .on_conflict_do_update(
                index_elements=["turn_id", "prompt_version_id"],
                set_={**update_cols, "created_at": func.now()},
            )
        )
        await session.execute(stmt)

    @staticmethod
    async def list_for_session(
        session: AsyncSession, session_id: uuid.UUID, variant: str | None = None
    ) -> list[Evaluation]:
        stmt = select(Evaluation).where(Evaluation.session_id == session_id)
        if variant is not None:
            stmt = stmt.where(Evaluation.evaluator_variant == variant)
        return list((await session.execute(stmt.order_by(Evaluation.created_at))).scalars().all())

    @staticmethod
    async def count_for_session(session: AsyncSession, session_id: uuid.UUID) -> int:
        stmt = select(func.count(Evaluation.id)).where(Evaluation.session_id == session_id)
        return int((await session.execute(stmt)).scalar() or 0)


class ReportRepository:
    @staticmethod
    async def get(session: AsyncSession, session_id: uuid.UUID) -> Report | None:
        stmt = select(Report).where(Report.session_id == session_id)
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def upsert(session: AsyncSession, values: dict[str, Any]) -> Report:
        update_cols = {k: v for k, v in values.items() if k != "session_id"}
        stmt = (
            pg_insert(Report)
            .values(id=uuid.uuid4(), **values)
            .on_conflict_do_update(
                index_elements=["session_id"], set_={**update_cols, "created_at": func.now()}
            )
        )
        await session.execute(stmt)
        report = await ReportRepository.get(session, values["session_id"])
        assert report is not None
        await session.refresh(report)
        return report

    @staticmethod
    async def latest_for_role(
        session: AsyncSession, user_id: uuid.UUID, role: str, before: datetime, exclude: uuid.UUID
    ) -> Report | None:
        stmt = (
            select(Report)
            .join(Session, Session.id == Report.session_id)
            .where(
                Session.user_id == user_id,
                func.lower(Session.role) == role.lower(),
                Session.id != exclude,
                Report.created_at < before,
            )
            .order_by(Report.created_at.desc())
        )
        return (await session.execute(stmt)).scalars().first()


class PromptVersionRepository:
    @staticmethod
    async def get_by_name_version(
        session: AsyncSession, name: str, version: int
    ) -> PromptVersion | None:
        stmt = select(PromptVersion).where(
            PromptVersion.name == name, PromptVersion.version == version
        )
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def create(
        session: AsyncSession,
        name: str,
        version: int,
        content_hash: str,
        strategy: str,
        template: str,
        model_hint: str | None = None,
    ) -> PromptVersion:
        pv = PromptVersion(
            name=name,
            version=version,
            content_hash=content_hash,
            strategy=strategy,
            template=template,
            model_hint=model_hint,
        )
        session.add(pv)
        await session.flush()
        return pv

    @staticmethod
    async def get_by_id(session: AsyncSession, pv_id: int) -> PromptVersion | None:
        return await session.get(PromptVersion, pv_id)


class LLMCallRepository:
    @staticmethod
    async def record_call(session: AsyncSession, **values: Any) -> LLMCall:
        call = LLMCall(**values)
        session.add(call)
        await session.flush()
        return call

    @staticmethod
    async def count_for_session(session: AsyncSession, session_id: uuid.UUID) -> int:
        stmt = select(func.count(LLMCall.id)).where(LLMCall.session_id == session_id)
        return int((await session.execute(stmt)).scalar() or 0)

    @staticmethod
    async def count_today(session: AsyncSession) -> int:
        stmt = select(func.count(LLMCall.id)).where(LLMCall.created_at >= _start_of_today())
        return int((await session.execute(stmt)).scalar() or 0)


class EvaluationRunRepository:
    @staticmethod
    async def create(session: AsyncSession, **values: Any) -> EvaluationRun:
        run = EvaluationRun(**values)
        session.add(run)
        await session.flush()
        return run

    @staticmethod
    async def add_cases(session: AsyncSession, rows: list[dict[str, Any]]) -> None:
        session.add_all([EvaluationRunCase(**row) for row in rows])
        await session.flush()

    @staticmethod
    async def list_recent(session: AsyncSession, limit: int = 20) -> list[EvaluationRun]:
        stmt = select(EvaluationRun).order_by(EvaluationRun.run_at.desc()).limit(limit)
        return list((await session.execute(stmt)).scalars().all())
