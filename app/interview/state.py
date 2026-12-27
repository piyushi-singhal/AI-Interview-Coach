"""Interview state, stage mix and the pure decision function (Spec §14.2-14.4).

Everything here is deterministic Python: the LLM never controls workflow (R5).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from app.core.config import settings
from app.core.enums import InterviewType, SessionStatus, Stage

# Proportions of core / scenario / behavioral (warm-up is always exactly 1).
# `situational` uses 0.25/0.375/0.25: the spec's proportion row (0.25/0.5/0.125)
# contradicts its own required n=8 table (2/3/2); these values reproduce the table.
# See docs/DECISIONS.md ADR-022.
_PROPORTIONS: dict[str, tuple[float, float, float]] = {
    InterviewType.TECHNICAL: (0.50, 0.25, 0.125),
    InterviewType.BEHAVIORAL: (0.125, 0.125, 0.625),
    InterviewType.SITUATIONAL: (0.25, 0.375, 0.25),
    InterviewType.MIXED: (0.375, 0.25, 0.25),
}
_LATER_STAGES = (Stage.CORE, Stage.SCENARIO, Stage.BEHAVIORAL)


def stage_mix(interview_type: InterviewType | str, n: int) -> dict[str, int]:
    """Deterministic stage counts for `n` primary questions (largest remainder method)."""
    if n < 1:
        raise ValueError("n must be >= 1")
    props = _PROPORTIONS[InterviewType(interview_type)]
    remaining = n - 1
    total = sum(props)
    quotas = [p / total * remaining for p in props]
    counts = [int(q) for q in quotas]
    leftover = remaining - sum(counts)
    # Largest remainder; ties broken in order core -> scenario -> behavioral.
    order = sorted(range(3), key=lambda i: (-(quotas[i] - counts[i]), i))
    for i in order[:leftover]:
        counts[i] += 1
    if n >= 5:
        for i in range(3):
            if counts[i] == 0 and props[i] >= 0.125:
                donor = max(range(3), key=lambda j: (counts[j], -j))
                counts[donor] -= 1
                counts[i] += 1
    result = {Stage.WARMUP.value: 1}
    for stage, count in zip(_LATER_STAGES, counts, strict=True):
        result[stage.value] = count
    return result


@dataclass(frozen=True)
class SessionConfig:
    num_questions: int
    max_follow_ups_per_question: int
    max_total_follow_ups: int
    voice_enabled: bool
    tts_enabled: bool
    evaluator_variant: str
    show_live_feedback: bool
    follow_up_score_ceiling: int
    candidate_profile_id: str | None = None

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> SessionConfig:
        return cls(
            num_questions=int(d.get("num_questions", settings.DEFAULT_NUM_QUESTIONS)),
            max_follow_ups_per_question=int(
                d.get("max_follow_ups_per_question", settings.DEFAULT_MAX_FOLLOW_UPS_PER_QUESTION)
            ),
            max_total_follow_ups=int(
                d.get("max_total_follow_ups", settings.DEFAULT_MAX_TOTAL_FOLLOW_UPS)
            ),
            voice_enabled=bool(d.get("voice_enabled", False)),
            tts_enabled=bool(d.get("tts_enabled", False)),
            evaluator_variant=str(
                d.get("evaluator_variant") or settings.DEFAULT_EVALUATOR_VARIANT.value
            ),
            show_live_feedback=bool(d.get("show_live_feedback", False)),
            follow_up_score_ceiling=int(
                d.get("follow_up_score_ceiling", settings.FOLLOW_UP_SCORE_CEILING)
            ),
            candidate_profile_id=d.get("candidate_profile_id") or None,
        )


def max_total_turns(cfg: SessionConfig, total_questions: int) -> int:
    """Hard termination cap: N primaries + N rephrases + follow-up budget + closing."""
    return 2 * total_questions + cfg.max_total_follow_ups + 1


@dataclass
class InterviewState:
    status: SessionStatus
    current_stage: Stage | None
    question_index: int
    total_questions: int
    current_competency: str | None
    follow_up_count: int
    total_follow_ups: int
    rephrase_count: int
    turn_count: int
    max_total_turns: int
    config: SessionConfig


class PlanItemLike(Protocol):
    @property
    def follow_up_allowed(self) -> bool: ...

    @property
    def max_follow_ups(self) -> int: ...


class EvaluationLike(Protocol):
    @property
    def score(self) -> int: ...

    @property
    def follow_up_needed(self) -> bool: ...

    @property
    def follow_up_focus(self) -> str | None: ...

    @property
    def flags(self) -> list[Any]: ...


class ActionKind(StrEnum):
    ADVANCE = "advance"
    FOLLOW_UP = "follow_up"
    CLOSE = "close"


class FollowUpMode(StrEnum):
    PROBE = "probe"
    REDIRECT = "redirect"
    REPHRASE = "rephrase"


@dataclass(frozen=True)
class Decision:
    kind: ActionKind
    mode: FollowUpMode | None = None
    focus: str | None = None
    reason: str = ""


def _advance_or_close(has_next: bool, reason: str) -> Decision:
    if has_next:
        return Decision(ActionKind.ADVANCE, reason=reason)
    return Decision(ActionKind.CLOSE, reason="finished")


def decide_next_action(state: InterviewState, item: PlanItemLike, ev: EvaluationLike) -> Decision:
    flags = set(ev.flags or [])
    per_q_ok = item.follow_up_allowed and state.follow_up_count < item.max_follow_ups
    total_ok = state.total_follow_ups < state.config.max_total_follow_ups
    caps_ok = per_q_ok and total_ok
    has_next = state.question_index < state.total_questions
    hard_cap_hit = state.turn_count + 1 >= state.max_total_turns

    if hard_cap_hit:
        return Decision(ActionKind.CLOSE, reason="turn_cap")

    if "clarification_request" in flags and state.rephrase_count < 1:
        return Decision(ActionKind.FOLLOW_UP, FollowUpMode.REPHRASE, reason="clarification_request")

    if flags & {"empty", "too_short", "irrelevant", "prompt_injection_attempt"}:
        if caps_ok:
            return Decision(ActionKind.FOLLOW_UP, FollowUpMode.REDIRECT, reason="redirect")
        return _advance_or_close(has_next, reason="redirect_budget_exhausted")

    if (
        ev.follow_up_needed
        and ev.score <= state.config.follow_up_score_ceiling
        and caps_ok
        and ev.follow_up_focus
    ):
        return Decision(
            ActionKind.FOLLOW_UP,
            FollowUpMode.PROBE,
            focus=ev.follow_up_focus,
            reason="evidence_gap",
        )

    return _advance_or_close(has_next, reason="complete")
