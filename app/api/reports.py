"""Reports and analytics (Spec §10.7, §8.6)."""

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Container, get_container, get_current_user, get_db, parse_uuid
from app.core.errors import NotFoundError
from app.db import analytics_sql as q
from app.db.models import User
from app.db.repositories import ReportRepository, SessionRepository

router = APIRouter(tags=["reports"])


@router.post("/sessions/{session_id}/report")
async def create_report(
    session_id: str,
    response: Response,
    regenerate: bool = False,
    user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> dict[str, Any]:
    report, created = await container.reports.generate(
        parse_uuid(session_id, "Session"), user.id, regenerate
    )
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return report


@router.get("/sessions/{session_id}/report")
async def get_report(
    session_id: str,
    user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> dict[str, Any]:
    return await container.reports.get_report(parse_uuid(session_id, "Session"), user.id)


@router.get("/sessions/{session_id}/report/previous")
async def previous_report(
    session_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Latest earlier report for the same role (powers 'Compare with previous attempt')."""
    sid = parse_uuid(session_id, "Session")
    sess = await SessionRepository.get_for_user(db, sid, user.id)
    current = await ReportRepository.get(db, sid)
    if sess is None or current is None:
        raise NotFoundError("Report not found")
    prev = await ReportRepository.latest_for_role(db, user.id, sess.role, current.created_at, sid)
    if prev is None:
        return {"previous": None}
    return {
        "previous": {
            "session_id": str(prev.session_id),
            "overall_score": float(prev.overall_score),
            "category_scores": prev.category_scores,
            "created_at": prev.created_at.isoformat(),
        }
    }


@router.get("/analytics/sessions")
async def analytics(
    role: str | None = None,
    from_: date | None = Query(default=None, alias="from"),
    to: date | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    sessions = await q.run_query(db, q.SCORE_TREND, user_id=user.id)
    if role:
        sessions = [s for s in sessions if s["role"].lower() == role.lower()]
    if from_:
        sessions = [
            s for s in sessions if s["ended_at"] and s["ended_at"][:10] >= from_.isoformat()
        ]
    if to:
        sessions = [s for s in sessions if s["ended_at"] and s["ended_at"][:10] <= to.isoformat()]
    category_trend = await q.run_query(db, q.CATEGORY_TREND, user_id=user.id)
    for row in category_trend:
        row["month"] = row["month"][:10] if row["month"] else None
    return {
        "sessions": sessions,
        "category_trend": category_trend,
        "weakest_competencies": await q.run_query(db, q.WEAKEST_COMPETENCIES, user_id=user.id),
        "repeated_gaps": await q.run_query(db, q.REPEATED_GAPS, user_id=user.id),
        "follow_up_stats": await q.run_query(db, q.FOLLOW_UP_STATS, user_id=user.id),
    }
