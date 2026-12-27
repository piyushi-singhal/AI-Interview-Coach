"""System endpoints: /health, /config/public, /prompts, /evaluation-runs (Spec §10.9)."""

from importlib.metadata import PackageNotFoundError, version
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Container, get_container, get_current_user, get_db
from app.core.config import settings
from app.core.errors import format_error_response
from app.db.models import User
from app.db.repositories import EvaluationRunRepository

router = APIRouter(tags=["system"])


def app_version() -> str:
    try:
        return version("ai-interview-coach")
    except PackageNotFoundError:
        return "0.1.0"


@router.get("/health")
async def health(container: Container = Depends(get_container)) -> Any:
    try:
        async with container.sessionmaker() as db:
            await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:  # noqa: BLE001
        db_ok = False
    if not db_ok or not container.registry.loaded:
        return format_error_response(
            "db_unavailable" if not db_ok else "service_unavailable",
            "Service is not healthy",
            {"db": "ok" if db_ok else "down", "registry": container.registry.loaded},
            503,
        )
    return JSONResponse(
        {
            "status": "ok",
            "db": "ok",
            "version": app_version(),
            "active_prompts": container.registry.active_versions(),
        }
    )


@router.get("/config/public")
async def public_config() -> dict[str, Any]:
    return {
        "stt_server_enabled": settings.STT_PROVIDER == "openai",
        "tts_server_enabled": settings.TTS_PROVIDER == "openai",
        "stt_model": settings.STT_MODEL or None,
        "max_audio_bytes": settings.MAX_AUDIO_BYTES,
        "max_answer_chars": settings.MAX_ANSWER_CHARS,
        "max_jd_chars": settings.MAX_JD_CHARS,
        "max_resume_bytes": settings.MAX_RESUME_BYTES,
        "llm_provider": str(settings.LLM_DEFAULT_PROVIDER),
        "defaults": {
            "num_questions": settings.DEFAULT_NUM_QUESTIONS,
            "max_follow_ups_per_question": settings.DEFAULT_MAX_FOLLOW_UPS_PER_QUESTION,
            "max_total_follow_ups": settings.DEFAULT_MAX_TOTAL_FOLLOW_UPS,
            "evaluator_variant": settings.DEFAULT_EVALUATOR_VARIANT.value,
        },
        "disclaimer": settings.DISCLAIMER,
    }


@router.get("/prompts")
async def prompts(
    user: User = Depends(get_current_user), container: Container = Depends(get_container)
) -> dict[str, Any]:
    reg = container.registry
    items = []
    for name, ver in sorted(reg.active_versions().items()):
        spec = reg.get(name, ver)
        items.append(
            {
                "name": name,
                "version": ver,
                "strategy": spec.strategy,
                "hash": reg.get_hash(name, ver),
                "prompt_version_id": reg.prompt_version_id(name, ver),
            }
        )
    return {"items": items}


@router.get("/evaluation-runs")
async def evaluation_runs(
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    runs = await EvaluationRunRepository.list_recent(db, limit)
    return {
        "items": [
            {
                "id": str(r.id),
                "run_at": r.run_at.isoformat(),
                "dataset_version": r.dataset_version,
                "prompt_versions": r.prompt_versions,
                "evaluator_variant": r.evaluator_variant,
                "provider": r.provider,
                "model": r.model,
                "metrics": r.metrics,
                "thresholds_passed": r.thresholds_passed,
                "git_sha": r.git_sha,
                "notes": r.notes,
            }
            for r in runs
        ]
    }
