"""FastAPI dependencies: container, DB session, current user, rate limiter (Spec §11.1)."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from dataclasses import dataclass

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, settings
from app.core.constants import AUTH_RATE_LIMIT_PER_MINUTE
from app.core.errors import NotFoundError, UnauthorizedError
from app.core.llm_gateway import LLMGateway
from app.core.security import decode_access_token
from app.db.models import Session, User
from app.db.repositories import SessionRepository, UserRepository
from app.evaluation.service import ReportService
from app.interview.orchestrator import Orchestrator
from app.interview.setup import SetupService
from app.profiles.service import ProfileService
from app.prompts.registry import PromptRegistry
from app.voice.stt import STTProvider
from app.voice.tts import TTSProvider


@dataclass
class Container:
    sessionmaker: async_sessionmaker[AsyncSession]
    gateway: LLMGateway
    registry: PromptRegistry
    setup: SetupService
    orchestrator: Orchestrator
    reports: ReportService
    profiles: ProfileService
    stt: STTProvider | None
    tts: TTSProvider | None


def _rate_limit_key(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        try:
            return "user:" + str(decode_access_token(auth[7:])["sub"])
        except UnauthorizedError:
            pass
    return "ip:" + get_remote_address(request)


def auth_ip_key(request: Request) -> str:
    """Per-IP key for /auth/* (stricter limit, Spec §19.4)."""
    return "auth-ip:" + get_remote_address(request)


limiter = Limiter(
    key_func=_rate_limit_key,
    default_limits=[f"{settings.RATE_LIMIT_PER_MINUTE}/minute"],
    headers_enabled=True,
    storage_uri="memory://",
)
AUTH_LIMIT = f"{AUTH_RATE_LIMIT_PER_MINUTE}/minute"
VOICE_LIMIT = "10/minute"
PROFILE_LIMIT = "5/minute"

_bearer = HTTPBearer(auto_error=False)


def get_container(request: Request) -> Container:
    container: Container = request.app.state.container
    return container


def get_settings() -> Settings:
    return settings


def get_gateway(container: Container = Depends(get_container)) -> LLMGateway:
    return container.gateway


def get_registry(container: Container = Depends(get_container)) -> PromptRegistry:
    return container.registry


async def get_db(
    container: Container = Depends(get_container),
) -> AsyncGenerator[AsyncSession, None]:
    """One transaction per request: commit on success, roll back on error."""
    async with container.sessionmaker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    if creds is None or creds.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing bearer token")
    payload = decode_access_token(creds.credentials)
    try:
        user_id = uuid.UUID(str(payload["sub"]))
    except ValueError as exc:
        raise UnauthorizedError("Invalid access token") from exc
    user = await UserRepository.get_by_id(db, user_id)
    if user is None:
        raise UnauthorizedError("User no longer exists")
    request.state.user_id = str(user.id)
    return user


def parse_uuid(value: str, what: str = "Resource") -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise NotFoundError(f"{what} not found") from exc


async def get_session_for_user(
    session_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Session:
    sess = await SessionRepository.get_for_user(db, parse_uuid(session_id, "Session"), user.id)
    if sess is None:
        raise NotFoundError("Session not found")
    return sess
