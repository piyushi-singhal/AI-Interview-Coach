"""/sessions/{id}/evaluate/{turn_id} (Spec §10.5)."""

from typing import Any, Literal

from fastapi import APIRouter, Depends

from app.api.deps import Container, get_container, get_current_user, parse_uuid
from app.db.models import User

router = APIRouter(tags=["evaluation"])


@router.post("/sessions/{session_id}/evaluate/{turn_id}")
async def evaluate_turn(
    session_id: str,
    turn_id: str,
    variant: Literal["zero_shot", "few_shot"] | None = None,
    user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> dict[str, Any]:
    return await container.reports.reevaluate(
        parse_uuid(session_id, "Session"), user.id, parse_uuid(turn_id, "Turn"), variant
    )
