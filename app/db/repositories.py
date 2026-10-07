from datetime import datetime, timezone
from typing import Any
import uuid

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import LLMCall, PromptVersion, Question, Report, RoleProfile, Session, Turn, User


class UserRepository:
    @staticmethod
    async def get_by_id(session: AsyncSession, user_id: uuid.UUID) -> User | None:
        return await session.get(User, user_id)

    @staticmethod
    async def get_by_email(session: AsyncSession, email: str) -> User | None:
        stmt = select(User).where(func.lower(User.email) == email.lower().strip())
        result = await session.execute(stmt)
        return result.scalars().first()

    @staticmethod
    async def create(session: AsyncSession, name: str, email: str, password_hash: str) -> User:
        user = User(
            name=name.strip(),
            email=email.lower().strip(),
            password_hash=password_hash,
        )
        session.add(user)
        await session.flush()
        return user

    @staticmethod
    async def update_last_login(session: AsyncSession, user_id: uuid.UUID) -> None:
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(last_login_at=datetime.now(timezone.utc))
        )
        await session.execute(stmt)

    @staticmethod
    async def delete(session: AsyncSession, user_id: uuid.UUID) -> bool:
        stmt = delete(User).where(User.id == user_id)
        result = await session.execute(stmt)
        return (result.rowcount or 0) > 0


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
            current_stage="warmup",
            question_index=0,
            follow_up_count=0,
            total_follow_ups=0,
            turn_count=0,
        )
        session.add(sess)
        await session.flush()
        return sess

    @staticmethod
    async def get_by_id(
        session: AsyncSession,
        session_id: uuid.UUID,
        user_id: uuid.UUID | None = None,
        load_relations: bool = False,
    ) -> Session | None:
        query = select(Session).where(Session.id == session_id)
        if user_id is not None:
            query = query.where(Session.user_id == user_id)
        if load_relations:
            query = query.options(
                selectinload(Session.role_profile),
                selectinload(Session.questions),
                selectinload(Session.turns),
                selectinload(Session.report),
            )
        result = await session.execute(query)
        return result.scalars().first()

    @staticmethod
    async def list_for_user(
        session: AsyncSession,
        user_id: uuid.UUID,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Session], int]:
        base_filter = [Session.user_id == user_id]
        if status:
            base_filter.append(Session.status == status)

        # Count total
        count_stmt = select(func.count(Session.id)).where(*base_filter)
        total_count = (await session.execute(count_stmt)).scalar() or 0

        # Fetch page
        stmt = (
            select(Session)
            .where(*base_filter)
            .order_by(Session.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        result = await session.execute(stmt)
        return list(result.scalars().all()), total_count

    @staticmethod
    async def count_today_for_user(session: AsyncSession, user_id: uuid.UUID) -> int:
        now = datetime.now(timezone.utc)
        start_of_day = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
        stmt = select(func.count(Session.id)).where(
            Session.user_id == user_id,
            Session.created_at >= start_of_day,
        )
        return (await session.execute(stmt)).scalar() or 0

    @staticmethod
    async def update_status(
        session: AsyncSession,
        session_id: uuid.UUID,
        status: str,
        completion_reason: str | None = None,
    ) -> Session | None:
        sess = await session.get(Session, session_id)
        if not sess:
            return None
        sess.status = status
        if completion_reason is not None:
            sess.completion_reason = completion_reason
        if status in ("completed", "abandoned"):
            sess.ended_at = datetime.now(timezone.utc)
        elif status == "in_progress" and not sess.started_at:
            sess.started_at = datetime.now(timezone.utc)
        await session.flush()
        return sess

    @staticmethod
    async def delete(session: AsyncSession, session_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        stmt = delete(Session).where(Session.id == session_id, Session.user_id == user_id)
        result = await session.execute(stmt)
        return (result.rowcount or 0) > 0

    @staticmethod
    async def get_open_turn(session: AsyncSession, session_id: uuid.UUID) -> Turn | None:
        stmt = (
            select(Turn)
            .where(
                Turn.session_id == session_id,
                Turn.candidate_text.is_(None),
                Turn.message_type != "closing",
            )
            .order_by(Turn.turn_no.desc())
        )
        result = await session.execute(stmt)
        return result.scalars().first()


class TurnRepository:
    @staticmethod
    async def create(
        session: AsyncSession,
        session_id: uuid.UUID,
        turn_no: int,
        stage: str,
        message_type: str,
        interviewer_text: str,
        question_id: uuid.UUID | None = None,
        parent_turn_id: uuid.UUID | None = None,
        is_follow_up: bool = False,
        follow_up_index: int = 0,
        interviewer_prompt_version_id: int | None = None,
        interviewer_latency_ms: int | None = None,
    ) -> Turn:
        turn = Turn(
            session_id=session_id,
            turn_no=turn_no,
            stage=stage,
            message_type=message_type,
            interviewer_text=interviewer_text,
            question_id=question_id,
            parent_turn_id=parent_turn_id,
            is_follow_up=is_follow_up,
            follow_up_index=follow_up_index,
            interviewer_prompt_version_id=interviewer_prompt_version_id,
            interviewer_latency_ms=interviewer_latency_ms,
        )
        session.add(turn)
        await session.flush()
        return turn

    @staticmethod
    async def get_by_id(session: AsyncSession, turn_id: uuid.UUID) -> Turn | None:
        return await session.get(Turn, turn_id)

    @staticmethod
    async def list_for_session(session: AsyncSession, session_id: uuid.UUID) -> list[Turn]:
        stmt = (
            select(Turn)
            .where(Turn.session_id == session_id)
            .order_by(Turn.turn_no.asc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())


class PromptVersionRepository:
    @staticmethod
    async def get_by_name_version(
        session: AsyncSession, name: str, version: int
    ) -> PromptVersion | None:
        stmt = select(PromptVersion).where(
            PromptVersion.name == name, PromptVersion.version == version
        )
        result = await session.execute(stmt)
        return result.scalars().first()

    @staticmethod
    async def upsert(
        session: AsyncSession,
        name: str,
        version: int,
        content_hash: str,
        strategy: str,
        template: str,
        model_hint: str | None = None,
    ) -> PromptVersion:
        existing = await PromptVersionRepository.get_by_name_version(session, name, version)
        if existing:
            existing.content_hash = content_hash
            existing.strategy = strategy
            existing.template = template
            existing.model_hint = model_hint
            await session.flush()
            return existing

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


class LLMCallRepository:
    @staticmethod
    async def record_call(
        session: AsyncSession,
        purpose: str,
        provider: str,
        model: str,
        latency_ms: int,
        schema_valid_first_try: bool,
        status: str,
        session_id: uuid.UUID | None = None,
        turn_id: uuid.UUID | None = None,
        prompt_version_id: int | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        repair_attempts: int = 0,
        network_retries: int = 0,
        error_code: str | None = None,
    ) -> LLMCall:
        call = LLMCall(
            session_id=session_id,
            turn_id=turn_id,
            purpose=purpose,
            prompt_version_id=prompt_version_id,
            provider=provider,
            model=model,
            latency_ms=latency_ms,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            schema_valid_first_try=schema_valid_first_try,
            repair_attempts=repair_attempts,
            network_retries=network_retries,
            status=status,
            error_code=error_code,
        )
        session.add(call)
        await session.flush()
        return call
