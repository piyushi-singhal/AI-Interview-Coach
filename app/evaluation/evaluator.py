"""Evaluation engine: rubric-based, evidence-grounded scoring of one answer (Spec §11.8).

The engine works on plain objects (`EvaluatorContext`) so the benchmark harness can call
it without a database. It never produces text shown to the candidate (R4).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import structlog

from app.core.config import settings
from app.core.enums import EvaluatorVariant, LLMPurpose
from app.core.llm_gateway import LLMGateway, LLMResult, RenderedPrompt
from app.evaluation.grounding import ground_evidence
from app.evaluation.rubric import rubric_text, rubric_version
from app.evaluation.schemas import AnswerEvaluation
from app.prompts.registry import PromptRegistry

logger = structlog.get_logger("evaluator")

GROUNDING_REPAIR_MESSAGE = (
    "None of your evidence quotes appear verbatim in the candidate's answer. "
    "Quote exact text copied from the answer."
)
_HAS_ALNUM = re.compile(r"[A-Za-z0-9]")
# A "word" is 2+ letters or a number, so "I dont know" counts 2 and keyboard mash counts 1.
_WORD = re.compile(r"[^\W\d_]{2,}|\d+")


@dataclass(frozen=True)
class ThreadTurn:
    interviewer_text: str
    candidate_text: str


@dataclass(frozen=True)
class EvaluatorContext:
    """Everything the evaluator prompt may see. Evaluator-only data lives here (R4)."""

    role_title: str
    experience_level: str
    difficulty: str
    category: str
    competency_name: str
    competency_description: str
    objective: str
    expected_evidence: list[str]
    thread_questions: list[str]
    prior_answers: list[ThreadTurn]
    candidate_answer: str


@dataclass
class FinalEvaluation:
    """Evaluation after grounding/policy; `flags` may contain system flags."""

    score: int
    communication_score: int
    score_rationale: str
    evidence: list[str]
    strengths: list[str]
    gaps: list[str]
    suggested_improvement: str | None
    follow_up_needed: bool
    follow_up_reason: str | None
    follow_up_focus: str | None
    flags: list[str] = field(default_factory=list)

    def public_dict(self) -> dict[str, Any]:
        """Live-feedback view: everything except the audit-only follow_up_reason."""
        d = self.__dict__.copy()
        d.pop("follow_up_reason")
        return d


@dataclass
class EvaluationResult:
    evaluation: FinalEvaluation
    raw_evaluation: AnswerEvaluation | None
    llm_result: LLMResult[AnswerEvaluation] | None
    total_evidence_count: int
    unsupported_evidence_count: int
    prompt_name: str
    prompt_version_id: int | None
    rubric_version: str
    variant: str
    llm_results: list[LLMResult[AnswerEvaluation]] = field(default_factory=list)


def prompt_name_for(variant: EvaluatorVariant | str) -> str:
    return f"evaluator.{EvaluatorVariant(variant).value}"


def _non_answer(reason: str, flag: str) -> FinalEvaluation:
    return FinalEvaluation(
        score=1,
        communication_score=1,
        score_rationale=reason,
        evidence=[],
        strengths=[],
        gaps=[reason.rstrip(".")],
        suggested_improvement="Give a substantive answer to the question, with a specific example.",
        follow_up_needed=False,
        follow_up_reason=None,
        follow_up_focus=None,
        flags=[flag],
    )


class EvaluationEngine:
    def __init__(self, gateway: LLMGateway, registry: PromptRegistry) -> None:
        self.gateway = gateway
        self.registry = registry

    def _variables(self, ctx: EvaluatorContext, variant: EvaluatorVariant) -> dict[str, Any]:
        variables: dict[str, Any] = {
            "role_title": ctx.role_title,
            "experience_level": ctx.experience_level,
            "difficulty": ctx.difficulty,
            "category": ctx.category,
            "competency_name": ctx.competency_name,
            "competency_description": ctx.competency_description,
            "objective": ctx.objective,
            "expected_evidence": ctx.expected_evidence,
            "rubric_text": rubric_text(ctx.category, ctx.experience_level),
            "thread_questions": ctx.thread_questions,
            "prior_answers": [
                {"interviewer_text": t.interviewer_text, "candidate_text": t.candidate_text}
                for t in ctx.prior_answers
            ],
            "candidate_answer": ctx.candidate_answer,
        }
        if variant == EvaluatorVariant.FEW_SHOT:
            examples = self.registry.get("evaluator.fewshot_examples").examples
            variables["examples"] = [e for e in examples if e.get("category") == ctx.category]
        return variables

    async def evaluate(
        self,
        ctx: EvaluatorContext,
        variant: EvaluatorVariant | str,
        *,
        repair_grounding: bool = True,
        session_id: UUID | None = None,
        turn_id: UUID | None = None,
        config_override: Any = None,
    ) -> EvaluationResult:
        variant = EvaluatorVariant(variant)
        name = prompt_name_for(variant)
        pv_id = self.registry.prompt_version_id(name)

        # 1. Deterministic pre-checks: no content, or too few words to be an answer => no LLM call.
        answer = ctx.candidate_answer or ""
        if not _HAS_ALNUM.search(answer):
            final = _non_answer("No answer content provided.", "empty")
            return EvaluationResult(final, None, None, 0, 0, name, pv_id, rubric_version(), variant)
        if len(_WORD.findall(answer)) < settings.MIN_ANSWER_WORDS:
            final = _non_answer("The reply was too short to be an answer.", "too_short")
            return EvaluationResult(final, None, None, 0, 0, name, pv_id, rubric_version(), variant)

        prompt = self.registry.render(name, self._variables(ctx, variant))
        sources = [ctx.candidate_answer] + [t.candidate_text for t in ctx.prior_answers]

        result = await self.gateway.generate(
            prompt=prompt,
            schema=AnswerEvaluation,
            purpose=LLMPurpose.EVALUATOR,
            session_id=session_id,
            turn_id=turn_id,
            config_override=config_override,
        )
        results = [result]
        raw = result.parsed
        ev = raw
        grounding = ground_evidence(ev.evidence, sources, settings.EVIDENCE_FUZZY_THRESHOLD)
        flags: list[str] = list(ev.flags)

        if repair_grounding and ev.score >= 3 and ev.evidence and not grounding.grounded:
            result = await self._grounding_repair(prompt, ev, session_id, turn_id, config_override)
            results.append(result)
            ev = result.parsed
            grounding = ground_evidence(ev.evidence, sources, settings.EVIDENCE_FUZZY_THRESHOLD)
            flags = list(ev.flags)

        score = ev.score
        rationale = ev.score_rationale
        if repair_grounding and score >= 3 and not grounding.grounded:
            flags.append("ungrounded_evidence")
            score = 2
            rationale = f"{rationale} [score capped: no verifiable evidence]"

        final = FinalEvaluation(
            score=score,
            communication_score=ev.communication_score,
            score_rationale=rationale,
            evidence=grounding.grounded,
            strengths=list(ev.strengths),
            gaps=list(ev.gaps),
            suggested_improvement=ev.suggested_improvement,
            follow_up_needed=ev.follow_up_needed,
            follow_up_reason=ev.follow_up_reason,
            follow_up_focus=ev.follow_up_focus,
            flags=flags,
        )
        logger.info(
            "evaluation_done",
            score=final.score,
            flags=final.flags,
            unsupported_count=grounding.unsupported,
        )
        return EvaluationResult(
            evaluation=final,
            raw_evaluation=raw,
            llm_result=result,
            total_evidence_count=grounding.total,
            unsupported_evidence_count=grounding.unsupported,
            prompt_name=name,
            prompt_version_id=prompt.prompt_version_id,
            rubric_version=rubric_version(),
            variant=variant.value,
            llm_results=results,
        )

    async def _grounding_repair(
        self,
        prompt: RenderedPrompt,
        previous: AnswerEvaluation,
        session_id: UUID | None,
        turn_id: UUID | None,
        config_override: Any,
    ) -> LLMResult[AnswerEvaluation]:
        return await self.gateway.generate(
            prompt=prompt,
            schema=AnswerEvaluation,
            purpose=LLMPurpose.EVALUATOR,
            session_id=session_id,
            turn_id=turn_id,
            config_override=config_override,
            extra_messages=[
                {"role": "assistant", "content": previous.model_dump_json()},
                {"role": "user", "content": GROUNDING_REPAIR_MESSAGE},
            ],
        )
