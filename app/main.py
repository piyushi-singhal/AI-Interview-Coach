"""FastAPI application factory and startup sequence (Spec §11.1)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.api import auth, evaluation, interview, profiles, reports, sessions, system, voice
from app.api.deps import Container, limiter
from app.core.config import settings
from app.core.errors import (
    AppError,
    app_error_handler,
    format_error_response,
    http_exception_handler,
    unhandled_exception_handler,
    validation_error_handler,
)
from app.core.llm_gateway import LLMGateway
from app.core.logging import RequestIdAndLoggingMiddleware, setup_logging
from app.db.audit import DBAuditSink, DBCallCounter
from app.db.database import create_engine, create_sessionmaker
from app.evaluation.evaluator import EvaluationEngine
from app.evaluation.report import ReportEngine
from app.evaluation.service import ReportService
from app.interview.interviewer import InterviewerEngine
from app.interview.orchestrator import Orchestrator
from app.interview.planner import BlueprintGenerator, RoleAnalyzer
from app.interview.setup import SetupService
from app.profiles.service import ProfileService
from app.prompts.registry import PromptRegistry, PromptRegistryError
from app.voice.stt import get_stt_provider
from app.voice.tts import get_tts_provider

logger = structlog.get_logger("main")


def build_container(
    sessionmaker: async_sessionmaker[AsyncSession],
    registry: PromptRegistry,
    gateway: LLMGateway,
) -> Container:
    evaluator = EvaluationEngine(gateway, registry)
    return Container(
        sessionmaker=sessionmaker,
        gateway=gateway,
        registry=registry,
        setup=SetupService(
            sessionmaker, RoleAnalyzer(gateway, registry), BlueprintGenerator(gateway, registry)
        ),
        orchestrator=Orchestrator(sessionmaker, InterviewerEngine(gateway, registry), evaluator),
        reports=ReportService(sessionmaker, ReportEngine(gateway, registry), evaluator),
        profiles=ProfileService(sessionmaker, gateway, registry),
        stt=get_stt_provider(),
        tts=get_tts_provider(),
    )


async def load_registry(sessionmaker: async_sessionmaker[AsyncSession]) -> PromptRegistry:
    """Load + validate prompts, enforce immutability, mirror into prompt_versions."""
    registry = PromptRegistry()
    registry.load()
    ok, problems = registry.verify_lock()
    changed = [p for p in problems if "content changed" in p or "missing" in p]
    if changed:
        raise PromptRegistryError("Released prompt files were modified: " + "; ".join(changed))
    if not ok:
        logger.warning("prompt_lock_incomplete", problems=problems)
    async with sessionmaker() as db, db.begin():
        await registry.sync_to_db(db)
    return registry


def create_app(container: Container | None = None) -> FastAPI:
    setup_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = None
        if getattr(app.state, "container", None) is None:
            problems = settings.production_problems()
            if problems:
                raise RuntimeError("Refusing to start: " + "; ".join(problems))
            engine = create_engine()
            sm = create_sessionmaker(engine)
            registry = await load_registry(sm)
            gateway = LLMGateway(audit_sink=DBAuditSink(sm), call_counter=DBCallCounter(sm))
            missing = settings.missing_model_ids()
            if missing:
                logger.warning("llm_model_ids_missing", purposes=missing)
            app.state.container = build_container(sm, registry, gateway)
            logger.info("startup_complete", active_prompts=registry.active_versions())
        yield
        if engine is not None:
            await engine.dispose()

    app = FastAPI(
        title="AI Interview Coach API",
        version="0.1.0",
        lifespan=lifespan,
        description="Structured, evidence-grounded mock interview workflow.",
    )
    app.state.container = container
    app.state.limiter = limiter

    async def rate_limit_handler(request: Request, exc: Exception) -> JSONResponse:
        retry_after = "60"
        return format_error_response(
            "rate_limited",
            "Too many requests. Please slow down and retry shortly.",
            {"limit": str(getattr(exc, "detail", ""))},
            429,
            headers={"Retry-After": retry_after, "X-RateLimit-Remaining": "0"},
        )

    app.add_exception_handler(RateLimitExceeded, rate_limit_handler)
    app.add_exception_handler(AppError, app_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)

    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-RateLimit-Remaining", "Retry-After"],
    )
    app.add_middleware(RequestIdAndLoggingMiddleware)

    for router in (
        auth.router,
        sessions.router,
        profiles.router,
        interview.router,
        evaluation.router,
        voice.router,
        reports.router,
        system.router,
    ):
        app.include_router(router)
    return app
