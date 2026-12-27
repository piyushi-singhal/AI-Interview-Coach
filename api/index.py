"""Vercel serverless entrypoint: serves the FastAPI app under /api on the frontend's origin.

Differences from the container deployment (uvicorn, see docker/Dockerfile.api):
- The container is built lazily on the first request; serverless runtimes may skip ASGI
  lifespan events, so startup cannot rely on them.
- NullPool: a pooled asyncpg connection cannot outlive the event loop of one invocation.
- The "/api" prefix is stripped here (nginx strips it in the container setup).
"""

import asyncio
import os
from typing import Any

# Neon's DATABASE_URL points at its PgBouncer pooler, which breaks asyncpg prepared
# statements; use the direct endpoint when the integration provides one.
if os.environ.get("DATABASE_URL_UNPOOLED"):
    os.environ["DATABASE_URL"] = os.environ["DATABASE_URL_UNPOOLED"]

from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.llm_gateway import LLMGateway  # noqa: E402
from app.db.audit import DBAuditSink, DBCallCounter  # noqa: E402
from app.db.database import create_sessionmaker  # noqa: E402
from app.main import build_container, create_app, load_registry  # noqa: E402

PREFIX = "/api"

_inner = create_app()
_ready = False
_lock = asyncio.Lock()


async def _initialise() -> None:
    global _ready
    async with _lock:
        if _ready:
            return
        problems = settings.production_problems()
        if problems:
            raise RuntimeError("Refusing to start: " + "; ".join(problems))
        sm = create_sessionmaker(create_async_engine(settings.DATABASE_URL, poolclass=NullPool))
        registry = await load_registry(sm)
        gateway = LLMGateway(audit_sink=DBAuditSink(sm), call_counter=DBCallCounter(sm))
        _inner.state.container = build_container(sm, registry, gateway)
        _ready = True


def _client_from_forwarded(scope: dict[str, Any]) -> tuple[str, int] | None:
    # Vercel's edge sets X-Forwarded-For to the real client IP; rate limits key on it.
    for name, value in scope.get("headers", []):
        if name == b"x-forwarded-for":
            return value.decode("latin-1").split(",")[0].strip(), 0
    return scope.get("client")


async def app(scope: dict[str, Any], receive: Any, send: Any) -> None:
    if scope["type"] == "lifespan":
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                await send({"type": "lifespan.shutdown.complete"})
                return
    if not _ready:
        await _initialise()
    path: str = scope["path"]
    if path == PREFIX or path.startswith(PREFIX + "/"):
        path = path[len(PREFIX) :] or "/"
    scope = {
        **scope,
        "path": path,
        "raw_path": path.encode(),
        "client": _client_from_forwarded(scope),
    }
    await _inner(scope, receive, send)
