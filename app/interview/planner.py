"""Role Analyzer and Blueprint Generator (Spec §11.4, §11.5, §9.2)."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from rapidfuzz import fuzz

from app.core.config import settings
from app.core.enums import STAGE_ORDER, Difficulty, LLMPurpose, Stage
from app.core.errors import BlueprintInvalidError, LLMSchemaFailureError, PayloadTooLargeError
from app.core.llm_gateway import LLMGateway
from app.evaluation.grounding import normalize
from app.evaluation.schemas import (
    CandidateProfile,
    InterviewBlueprintLLM,
    QuestionAnchor,
    QuestionPlanItem,
    RoleProfile,
    RoleProfileLLM,
)
from app.interview.state import stage_mix
from app.prompts.registry import PromptRegistry

JD_MIN_NON_WS_CHARS = 40
_DIFFICULTY_LEVEL = {Difficulty.EASY: 0, Difficulty.MEDIUM: 1, Difficulty.HARD: 2}
_STAGE_RANK = {s.value: i for i, s in enumerate(STAGE_ORDER)}


def detect_source(jd_text: str | None) -> str:
    if jd_text is None or len("".join(jd_text.split())) < JD_MIN_NON_WS_CHARS:
        return "role_only"
    return "jd"


def _dedupe_skills(skills: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for s in skills:
        norm = " ".join(s.lower().split())
        if norm and norm not in seen:
            seen.add(norm)
            out.append(norm)
    return out


def postprocess_profile(profile: RoleProfileLLM, source: str) -> RoleProfile:
    data = profile.model_dump(mode="json")
    total = sum(c["weight"] for c in data["competencies"])
    n = len(data["competencies"])
    for c in data["competencies"]:
        c["weight"] = round(c["weight"] / total, 3) if total > 0 else round(1 / n, 3)
    data["skills"]["required"] = _dedupe_skills(data["skills"]["required"])
    preferred = _dedupe_skills(data["skills"]["preferred"])
    data["skills"]["preferred"] = [s for s in preferred if s not in data["skills"]["required"]]
    data["source"] = source
    return RoleProfile.model_validate(data)


class RoleAnalyzer:
    def __init__(self, gateway: LLMGateway, registry: PromptRegistry) -> None:
        self.gateway = gateway
        self.registry = registry

    async def analyze(
        self,
        *,
        role: str,
        experience_level: str,
        interview_type: str,
        jd_text: str | None,
        session_id: UUID | None = None,
        config_override: object = None,
    ) -> tuple[RoleProfile, int | None]:
        if jd_text is not None and len(jd_text) > settings.MAX_JD_CHARS:
            raise PayloadTooLargeError(
                f"Job description exceeds {settings.MAX_JD_CHARS} characters"
            )
        source = detect_source(jd_text)
        prompt = self.registry.render(
            "planner.role_analysis",
            {
                "role": role,
                "experience_level": experience_level,
                "interview_type": interview_type,
                "jd_text": jd_text if source == "jd" else None,
            },
        )
        result = await self.gateway.generate(
            prompt=prompt,
            schema=RoleProfileLLM,
            purpose=LLMPurpose.ROLE_ANALYSIS,
            session_id=session_id,
            config_override=config_override,  # type: ignore[arg-type]
        )
        return postprocess_profile(result.parsed, source), prompt.prompt_version_id


@dataclass(frozen=True)
class BlueprintSpec:
    num_questions: int
    interview_type: str
    difficulty: str
    max_follow_ups_per_question: int
    competency_ids: tuple[str, ...]
    top_competencies: tuple[str, ...]
    anchor_targets: tuple[tuple[str, str], ...] = ()  # (kind, name) from the confirmed profile
    min_anchored: int = 0
    max_anchored: int = 0

    @classmethod
    def build(
        cls,
        profile: RoleProfile,
        num_questions: int,
        interview_type: str,
        difficulty: str,
        max_follow_ups_per_question: int,
        candidate: CandidateProfile | None = None,
    ) -> BlueprintSpec:
        ranked = sorted(profile.competencies, key=lambda c: -c.weight)
        k = min(num_questions - 1, 4)
        targets = anchor_targets(candidate)
        mix = stage_mix(interview_type, num_questions)
        slots = mix.get(Stage.CORE.value, 0) + mix.get(Stage.SCENARIO.value, 0)
        max_anchored = min(settings.MAX_PROFILE_ANCHORED_QUESTIONS, slots) if targets else 0
        return cls(
            num_questions=num_questions,
            interview_type=interview_type,
            difficulty=difficulty,
            max_follow_ups_per_question=max_follow_ups_per_question,
            competency_ids=tuple(c.id for c in profile.competencies),
            top_competencies=tuple(c.id for c in ranked[:k]),
            anchor_targets=targets,
            min_anchored=min(2, max_anchored, len(targets)),
            max_anchored=max_anchored,
        )


ANCHOR_STAGES = {Stage.CORE.value, Stage.SCENARIO.value}


def anchor_targets(candidate: CandidateProfile | None) -> tuple[tuple[str, str], ...]:
    if candidate is None:
        return ()
    return tuple(
        [("project", p.name) for p in candidate.projects]
        + [("experience", e.organisation) for e in candidate.experience]
    )


def _match_anchor(anchor: QuestionAnchor, spec: BlueprintSpec) -> QuestionAnchor | None:
    """Canonicalise an anchor to a profile item (exact, then fuzzy); None when it matches nothing."""
    name = normalize(anchor.name)
    best: tuple[int, tuple[str, str]] | None = None
    for kind, target in spec.anchor_targets:
        if kind != anchor.kind:
            continue
        score = 100 if normalize(target) == name else int(fuzz.ratio(normalize(target), name))
        if score >= 90 and (best is None or score > best[0]):
            best = (score, (kind, target))
    if best is None:
        return None
    return QuestionAnchor(kind=best[1][0], name=best[1][1])  # type: ignore[arg-type]


def fix_blueprint(items: Sequence[QuestionPlanItem], spec: BlueprintSpec) -> list[QuestionPlanItem]:
    """Repair benign problems only: stage order, numbering, follow-up caps."""
    ordered = sorted(items, key=lambda it: _STAGE_RANK[Stage(it.stage).value])
    fixed: list[QuestionPlanItem] = []
    anchored = 0
    for i, it in enumerate(ordered, start=1):
        allowed = it.follow_up_allowed and spec.max_follow_ups_per_question > 0
        max_fu = min(max(it.max_follow_ups, 1), spec.max_follow_ups_per_question) if allowed else 0
        # Anchors outside core/scenario, beyond the limit, or naming nothing in the profile are dropped.
        anchor = it.anchor
        if anchor is not None:
            anchor = _match_anchor(anchor, spec) if Stage(it.stage).value in ANCHOR_STAGES else None
            if anchor is not None and anchored >= spec.max_anchored:
                anchor = None
            anchored += anchor is not None
        fixed.append(
            it.model_copy(
                update={
                    "sequence_no": i,
                    "follow_up_allowed": allowed,
                    "max_follow_ups": max_fu,
                    "anchor": anchor,
                }
            )
        )
    return fixed


def validate_blueprint(items: Sequence[QuestionPlanItem], spec: BlueprintSpec) -> None:
    """The 9 semantic rules of Spec §9.2. Raises ValueError with a precise message."""
    n = spec.num_questions
    if len(items) != n:
        raise ValueError(f"blueprint must contain exactly {n} items; got {len(items)}")
    seqs = [it.sequence_no for it in items]
    if seqs != list(range(1, n + 1)):
        raise ValueError(f"sequence_no must be exactly 1..{n} in order; got {seqs}")
    expected_mix = stage_mix(spec.interview_type, n)
    got_mix = dict.fromkeys(expected_mix, 0) | dict(Counter(Stage(it.stage).value for it in items))
    if got_mix != expected_mix:
        raise ValueError(f"stage counts must be {expected_mix}; got {got_mix}")
    ranks = [_STAGE_RANK[Stage(it.stage).value] for it in items]
    if ranks != sorted(ranks):
        raise ValueError("stages must be ordered warmup, core, scenario, behavioral")
    if items[0].stage != Stage.WARMUP or items[0].question_type != "background":
        raise ValueError("item 1 must be a warmup question with question_type 'background'")
    unknown = sorted({it.competency for it in items} - set(spec.competency_ids))
    if unknown:
        raise ValueError(f"unknown competency ids {unknown}; use only {list(spec.competency_ids)}")
    covered = {it.competency for it in items}
    missing = [c for c in spec.top_competencies if c not in covered]
    if missing:
        raise ValueError(f"competencies {missing} must each be covered by at least one question")
    for i, a in enumerate(items):
        for b in items[i + 1 :]:
            if fuzz.ratio(a.question.lower(), b.question.lower()) >= 85:
                raise ValueError(
                    f"questions {a.sequence_no} and {b.sequence_no} are duplicates or near-duplicates"
                )
    for it in items:
        if not it.follow_up_allowed and it.max_follow_ups != 0:
            raise ValueError(f"item {it.sequence_no}: max_follow_ups must be 0 when not allowed")
        if it.follow_up_allowed and not 1 <= it.max_follow_ups <= spec.max_follow_ups_per_question:
            raise ValueError(
                f"item {it.sequence_no}: max_follow_ups must be between 1 and "
                f"{spec.max_follow_ups_per_question}"
            )
    target = _DIFFICULTY_LEVEL[Difficulty(spec.difficulty)]
    levels = [_DIFFICULTY_LEVEL[Difficulty(it.difficulty)] for it in items]
    if sum(1 for lv in levels if lv == target) < 0.6 * n:
        raise ValueError(f"at least 60% of items must have difficulty '{spec.difficulty}'")
    if any(abs(lv - target) > 1 for lv in levels):
        raise ValueError("difficulty may differ from the session difficulty by at most one level")
    n_anchored = sum(1 for it in items if it.anchor is not None)
    if n_anchored < spec.min_anchored:
        names = [name for _, name in spec.anchor_targets]
        raise ValueError(
            f"at least {spec.min_anchored} core/scenario items must be anchored to the candidate's "
            f"profile (exact names: {names}); got {n_anchored}"
        )
    if n_anchored > spec.max_anchored:
        raise ValueError(f"at most {spec.max_anchored} items may be anchored; got {n_anchored}")
    for it in items:
        if it.anchor is not None and Stage(it.stage).value not in ANCHOR_STAGES:
            raise ValueError(f"item {it.sequence_no}: anchored items must be core or scenario")


class BlueprintGenerator:
    def __init__(self, gateway: LLMGateway, registry: PromptRegistry) -> None:
        self.gateway = gateway
        self.registry = registry

    async def generate(
        self,
        *,
        profile: RoleProfile,
        num_questions: int,
        interview_type: str,
        difficulty: str,
        experience_level: str,
        max_follow_ups_per_question: int,
        candidate: CandidateProfile | None = None,
        session_id: UUID | None = None,
        config_override: object = None,
    ) -> tuple[list[QuestionPlanItem], int | None]:
        spec = BlueprintSpec.build(
            profile,
            num_questions,
            interview_type,
            difficulty,
            max_follow_ups_per_question,
            candidate,
        )
        mix = stage_mix(interview_type, num_questions)
        prompt = self.registry.render(
            "planner.blueprint",
            {
                "role_profile_json": json.dumps(
                    profile.model_dump(mode="json"), ensure_ascii=False
                ),
                "candidate_profile_json": (
                    json.dumps(candidate.model_dump(mode="json"), ensure_ascii=False)
                    if spec.anchor_targets and candidate is not None
                    else None
                ),
                "min_anchored": spec.min_anchored,
                "max_anchored": spec.max_anchored,
                "num_questions": num_questions,
                "stage_mix": mix,
                "difficulty": difficulty,
                "experience_level": experience_level,
                "interview_type": interview_type,
                "max_follow_ups_per_question": max_follow_ups_per_question,
            },
        )

        def validator(bp: InterviewBlueprintLLM) -> None:
            # Benign problems are fixed deterministically, so only unfixable ones cost a repair call.
            validate_blueprint(fix_blueprint(bp.items, spec), spec)

        try:
            result = await self.gateway.generate(
                prompt=prompt,
                schema=InterviewBlueprintLLM,
                purpose=LLMPurpose.BLUEPRINT,
                validators=[validator],
                session_id=session_id,
                config_override=config_override,  # type: ignore[arg-type]
            )
        except LLMSchemaFailureError as exc:
            raise BlueprintInvalidError() from exc
        return fix_blueprint(result.parsed.items, spec), prompt.prompt_version_id
