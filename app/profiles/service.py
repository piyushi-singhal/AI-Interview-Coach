"""Candidate profiles: extraction call, grounding against the resume, removal-only edits (E1)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

import structlog
from rapidfuzz import fuzz
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.enums import LLMPurpose
from app.core.errors import AppValidationError, NotFoundError
from app.core.llm_gateway import LLMGateway
from app.db.models import CandidateProfileRecord
from app.db.repositories import CandidateProfileRepository
from app.evaluation.grounding import normalize
from app.evaluation.schemas import CandidateProfile
from app.profiles.extract import source_sha256
from app.prompts.registry import PromptRegistry

logger = structlog.get_logger("profiles")

PROMPT_NAME = "planner.candidate_profile"


def appears_in(item: str, source_norm: str, threshold: int) -> bool:
    """True when `item` is written in the resume (exact, then fuzzy for longer items)."""
    q = normalize(item)
    if not q:
        return False
    if q in source_norm:
        return True
    return len(q) >= 4 and fuzz.partial_ratio(q, source_norm) >= threshold


def ground_profile(profile: CandidateProfile, resume_text: str) -> tuple[CandidateProfile, int]:
    """Drop items that do not appear in the resume; return the profile and the dropped count."""
    src = normalize(resume_text)
    t = settings.PROFILE_FUZZY_THRESHOLD
    dropped = 0

    def keep(items: list[str]) -> list[str]:
        nonlocal dropped
        kept = [s for s in items if appears_in(s, src, t)]
        dropped += len(items) - len(kept)
        return kept

    projects = []
    for p in profile.projects:
        if not appears_in(p.name, src, t):
            dropped += 1
            continue
        projects.append(p.model_copy(update={"claimed_metrics": keep(p.claimed_metrics)}))
    experience = []
    for e in profile.experience:
        if not appears_in(e.organisation, src, t):
            dropped += 1
            continue
        experience.append(e)
    grounded = profile.model_copy(
        update={"skills": keep(profile.skills), "projects": projects, "experience": experience}
    )
    return grounded, dropped


def is_removal_only(new: Any, old: Any) -> bool:
    """`new` may drop list items, nested list items or optional values, but never add or change."""
    if isinstance(new, dict) and isinstance(old, dict):
        return set(new) == set(old) and all(is_removal_only(new[k], old[k]) for k in new)
    if isinstance(new, list) and isinstance(old, list):
        remaining = list(old)
        for item in new:
            match = next((o for o in remaining if is_removal_only(item, o)), None)
            if match is None:
                return False
            remaining.remove(match)
        return True
    return new is None or new == old


def profile_label(profile: CandidateProfile, requested: str | None) -> str:
    if requested and requested.strip():
        return requested.strip()[:80]
    if profile.headline:
        return profile.headline[:80]
    return "My resume"


@dataclass(frozen=True)
class ProfileDraft:
    record: CandidateProfileRecord
    created: bool


class ProfileService:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        gateway: LLMGateway,
        registry: PromptRegistry,
    ) -> None:
        self.sm = sessionmaker
        self.gateway = gateway
        self.registry = registry

    async def analyse(
        self, user_id: uuid.UUID, resume_text: str, label: str | None
    ) -> ProfileDraft:
        sha = source_sha256(resume_text)
        async with self.sm() as db:
            existing = await CandidateProfileRepository.get_by_source(db, user_id, sha)
            if existing is not None:
                return ProfileDraft(existing, created=False)

        prompt = self.registry.render(PROMPT_NAME, {"resume_text": resume_text})
        result = await self.gateway.generate(
            prompt=prompt, schema=CandidateProfile, purpose=LLMPurpose.CANDIDATE_PROFILE
        )
        profile, dropped = ground_profile(result.parsed, resume_text)

        async with self.sm() as db, db.begin():
            record = await CandidateProfileRepository.create(
                db,
                user_id=user_id,
                label=profile_label(profile, label),
                source_sha256=sha,
                profile=profile.model_dump(mode="json"),
                ungrounded_item_count=dropped,
                prompt_version_id=prompt.prompt_version_id,
            )
        logger.info(
            "candidate_profile_created",
            profile_id=str(record.id),
            projects=len(profile.projects),
            ungrounded=dropped,
        )
        return ProfileDraft(record, created=True)

    async def get(self, user_id: uuid.UUID, profile_id: uuid.UUID) -> CandidateProfileRecord:
        async with self.sm() as db:
            record = await CandidateProfileRepository.get_for_user(db, profile_id, user_id)
        if record is None:
            raise NotFoundError("Profile not found")
        return record

    async def update(
        self,
        user_id: uuid.UUID,
        profile_id: uuid.UUID,
        profile: CandidateProfile,
        label: str | None,
    ) -> CandidateProfileRecord:
        async with self.sm() as db, db.begin():
            record = await CandidateProfileRepository.get_for_user(
                db, profile_id, user_id, for_update=True
            )
            if record is None:
                raise NotFoundError("Profile not found")
            new = profile.model_dump(mode="json")
            if not is_removal_only(new, record.profile):
                raise AppValidationError(
                    "Profile edits may only remove items. Re-upload the resume to change content.",
                    details={"field": "profile"},
                )
            record.profile = new
            if label and label.strip():
                record.label = label.strip()[:80]
            await db.flush()
        return record

    async def list(self, user_id: uuid.UUID) -> list[CandidateProfileRecord]:
        async with self.sm() as db:
            return await CandidateProfileRepository.list_for_user(db, user_id)

    async def delete(self, user_id: uuid.UUID, profile_id: uuid.UUID) -> None:
        async with self.sm() as db, db.begin():
            if not await CandidateProfileRepository.delete_for_user(db, profile_id, user_id):
                raise NotFoundError("Profile not found")
