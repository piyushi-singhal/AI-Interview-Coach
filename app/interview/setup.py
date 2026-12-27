"""Session setup pipeline: analyze-role and blueprint persistence (Spec §10.3, §11.4-11.5)."""

from __future__ import annotations

import uuid
from collections import Counter
from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.enums import SessionStatus
from app.core.errors import ConflictError, NotFoundError
from app.db.models import Session
from app.db.repositories import (
    CandidateProfileRepository,
    QuestionRepository,
    RoleProfileRepository,
    SessionRepository,
)
from app.evaluation.schemas import CandidateProfile, QuestionPlanItem, RoleProfile
from app.interview.planner import BlueprintGenerator, RoleAnalyzer
from app.interview.state import SessionConfig

logger = structlog.get_logger("setup")

JD_CONFIG_KEY = "_jd_text"


def role_profile_out(rp: Any) -> dict[str, Any]:
    return {
        "title": rp.title,
        "source": rp.source,
        "skills": rp.skills,
        "responsibilities": rp.responsibilities,
        "competencies": rp.competencies,
        "keywords": rp.keywords,
    }


def blueprint_summary(
    questions: list[Any], competencies: list[dict[str, Any]], debug: bool = False
) -> dict[str, Any]:
    stages = {"warmup": 0, "core": 0, "scenario": 0, "behavioral": 0}
    for q in questions:
        stages[q.stage] += 1
    per_comp = Counter(q.competency for q in questions)
    comps = [
        {
            "id": c["id"],
            "name": c["name"],
            "category": c["category"],
            "n_questions": per_comp.get(c["id"], 0),
        }
        for c in competencies
    ]
    anchors = [q.anchor["name"] for q in questions if getattr(q, "anchor", None)]
    out: dict[str, Any] = {
        "total_questions": len(questions),
        "stages": stages,
        "competencies": comps,
        "anchored_questions": len(anchors),
        "anchored_to": sorted(set(anchors)),
    }
    if debug:
        out["plan"] = [
            {
                "sequence_no": q.sequence_no,
                "stage": q.stage,
                "competency": q.competency,
                "difficulty": q.difficulty,
                "question_type": q.question_type,
                "question": q.question_text,
                "objective": q.objective,
                "expected_evidence": q.expected_evidence,
                "follow_up_allowed": q.follow_up_allowed,
                "max_follow_ups": q.max_follow_ups,
                "anchor": getattr(q, "anchor", None),
            }
            for q in questions
        ]
    return out


class SetupService:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        analyzer: RoleAnalyzer,
        blueprints: BlueprintGenerator,
    ) -> None:
        self.sm = sessionmaker
        self.analyzer = analyzer
        self.blueprints = blueprints

    async def _get(
        self, db: AsyncSession, sid: uuid.UUID, uid: uuid.UUID, lock: bool = False
    ) -> Session:
        sess = await SessionRepository.get_for_user(db, sid, uid, for_update=lock)
        if sess is None:
            raise NotFoundError("Session not found")
        return sess

    async def analyze_role(
        self, session_id: uuid.UUID, user_id: uuid.UUID, jd_override: str | None
    ) -> RoleProfile:
        async with self.sm() as db:
            sess = await self._get(db, session_id, user_id)
            if sess.status not in (SessionStatus.DRAFT, SessionStatus.READY):
                raise ConflictError(
                    message="Role analysis is only allowed before the interview starts"
                )
            existing = await RoleProfileRepository.get(db, session_id)
            jd_text = jd_override
            if jd_text is None:
                jd_text = sess.config.get(JD_CONFIG_KEY) or (existing.raw_jd if existing else None)
            role, level, itype = sess.role, sess.experience_level, sess.interview_type

        profile, pv_id = await self.analyzer.analyze(
            role=role,
            experience_level=level,
            interview_type=itype,
            jd_text=jd_text,
            session_id=session_id,
        )

        async with self.sm() as db, db.begin():
            sess = await self._get(db, session_id, user_id, lock=True)
            if sess.status not in (SessionStatus.DRAFT, SessionStatus.READY):
                raise ConflictError(
                    message="Role analysis is only allowed before the interview starts"
                )
            data = profile.model_dump(mode="json")
            await RoleProfileRepository.upsert(
                db,
                session_id,
                title=data["title"],
                source=data["source"],
                skills=data["skills"],
                responsibilities=data["responsibilities"],
                competencies=data["competencies"],
                keywords=data["keywords"],
                raw_jd=jd_text,
                prompt_version_id=pv_id,
            )
            await QuestionRepository.delete_for_session(db, session_id)
            config = dict(sess.config)
            config.pop(JD_CONFIG_KEY, None)
            sess.config = config
            sess.status = SessionStatus.DRAFT.value
            sess.question_index = 0
        logger.info("role_analyzed", session_id=str(session_id), source=profile.source)
        return profile

    async def build_blueprint(
        self,
        session_id: uuid.UUID,
        user_id: uuid.UUID,
        num_questions: int | None,
        debug: bool = False,
    ) -> dict[str, Any]:
        async with self.sm() as db:
            sess = await self._get(db, session_id, user_id)
            if sess.status not in (SessionStatus.DRAFT, SessionStatus.READY):
                raise ConflictError(
                    message="The plan can only be built before the interview starts"
                )
            rp = await RoleProfileRepository.get(db, session_id)
            if rp is None:
                raise ConflictError(message="Analyse the role before building the interview plan")
            profile = RoleProfile.model_validate(role_profile_out(rp))
            cfg = SessionConfig.from_dict(sess.config)
            candidate = None
            if cfg.candidate_profile_id:
                record = await CandidateProfileRepository.get_for_user(
                    db, uuid.UUID(cfg.candidate_profile_id), user_id
                )
                if record is not None:  # deleted since the session was created: plan without it
                    candidate = CandidateProfile.model_validate(record.profile)
            n = num_questions or cfg.num_questions
            itype, difficulty, level = sess.interview_type, sess.difficulty, sess.experience_level

        items, pv_id = await self.blueprints.generate(
            profile=profile,
            num_questions=n,
            interview_type=itype,
            difficulty=difficulty,
            experience_level=level,
            max_follow_ups_per_question=cfg.max_follow_ups_per_question,
            candidate=candidate,
            session_id=session_id,
        )
        categories = {c.id: c.category.value for c in profile.competencies}

        async with self.sm() as db, db.begin():
            sess = await self._get(db, session_id, user_id, lock=True)
            if sess.status not in (SessionStatus.DRAFT, SessionStatus.READY):
                raise ConflictError(
                    message="The plan can only be built before the interview starts"
                )
            await QuestionRepository.delete_for_session(db, session_id)
            await db.flush()
            questions = await QuestionRepository.bulk_create(
                db, [self._row(session_id, it, categories, pv_id) for it in items]
            )
            config = dict(sess.config)
            config["num_questions"] = n
            sess.config = config
            sess.status = SessionStatus.READY.value
            sess.question_index = 0
        logger.info("blueprint_ready", session_id=str(session_id), n_questions=n)
        return blueprint_summary(
            questions, [c.model_dump(mode="json") for c in profile.competencies], debug
        )

    @staticmethod
    def _row(
        session_id: uuid.UUID, it: QuestionPlanItem, categories: dict[str, str], pv_id: int | None
    ) -> dict[str, Any]:
        return {
            "session_id": session_id,
            "sequence_no": it.sequence_no,
            "stage": str(it.stage.value if hasattr(it.stage, "value") else it.stage),
            "competency": it.competency,
            "category": categories[it.competency],
            "difficulty": it.difficulty.value,
            "question_type": it.question_type.value,
            "question_text": it.question,
            "objective": it.objective,
            "expected_evidence": it.expected_evidence,
            "follow_up_allowed": it.follow_up_allowed,
            "max_follow_ups": it.max_follow_ups,
            "anchor": it.anchor.model_dump(mode="json") if it.anchor else None,
            "prompt_version_id": pv_id,
        }
