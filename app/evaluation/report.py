"""Report engine: deterministic aggregation (D6) + LLM narrative (Spec §11.9)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID

from rapidfuzz import fuzz

from app.core.constants import CATEGORY_WEIGHTS, DISCLAIMER, SCORE_MAX, SCORE_MIN
from app.core.enums import Category, LLMPurpose
from app.core.llm_gateway import LLMGateway
from app.evaluation.schemas import (
    AnswerRef,
    CompetencyScore,
    Coverage,
    FinalReport,
    ReportNarrative,
)
from app.prompts.registry import PromptRegistry


class EvalLike(Protocol):
    flags: list[Any]


def select_final_evaluation(thread_evals: Sequence[EvalLike]) -> EvalLike | None:
    """Latest evaluation in a thread whose flags exclude clarification_request (else latest).

    `thread_evals` must be ordered oldest -> newest.
    """
    if not thread_evals:
        return None
    for ev in reversed(thread_evals):
        if "clarification_request" not in (ev.flags or []):
            return ev
    return thread_evals[-1]


@dataclass(frozen=True)
class QuestionOutcome:
    question_id: str
    sequence_no: int
    competency: str
    competency_name: str
    category: str
    question_text: str
    score: int
    communication_score: int
    strengths: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    suggested_improvement: str | None = None


@dataclass
class Aggregation:
    overall_score: float
    category_scores: dict[str, float]
    competency_scores: list[CompetencyScore]
    strongest: list[AnswerRef]
    weakest: list[AnswerRef]
    coverage: Coverage


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def _ref(o: QuestionOutcome) -> AnswerRef:
    return AnswerRef(
        question_id=o.question_id,
        question_number=o.sequence_no,
        question=o.question_text,
        score=o.score,
        evidence=list(o.evidence),
        suggested_improvement=o.suggested_improvement,
    )


def aggregate(outcomes: Sequence[QuestionOutcome], planned: int) -> Aggregation:
    if not outcomes:
        raise ValueError("cannot aggregate a report without evaluations")

    comp_groups: dict[str, list[QuestionOutcome]] = {}
    for o in outcomes:
        comp_groups.setdefault(o.competency, []).append(o)
    competency_scores = [
        CompetencyScore(
            competency=comp,
            name=group[0].competency_name,
            category=Category(group[0].category),
            score=round(_mean([o.score for o in group]), 2),
            n_questions=len(group),
        )
        for comp, group in comp_groups.items()
    ]

    category_scores: dict[str, float] = {}
    for cat in (Category.TECHNICAL, Category.PROBLEM_SOLVING, Category.BEHAVIORAL):
        vals = [o.score for o in outcomes if o.category == cat]
        if vals:
            category_scores[cat.value] = round(_mean(vals), 2)
    category_scores[Category.COMMUNICATION.value] = round(
        _mean([o.communication_score for o in outcomes]), 2
    )

    weight_sum = sum(CATEGORY_WEIGHTS[c] for c in category_scores)
    overall = sum(CATEGORY_WEIGHTS[c] * s for c, s in category_scores.items()) / weight_sum
    overall = min(float(SCORE_MAX), max(float(SCORE_MIN), round(overall, 2)))

    strongest = sorted(
        (o for o in outcomes if o.score >= 3),
        key=lambda o: (-o.score, -o.communication_score, o.sequence_no),
    )[:2]
    strong_ids = {o.question_id for o in strongest}
    weakest = sorted(
        (o for o in outcomes if o.score <= 3 and o.question_id not in strong_ids),
        key=lambda o: (o.score, o.sequence_no),
    )[:2]

    return Aggregation(
        overall_score=overall,
        category_scores=category_scores,
        competency_scores=competency_scores,
        strongest=[_ref(o) for o in strongest],
        weakest=[_ref(o) for o in weakest],
        coverage=Coverage(answered=len(outcomes), planned=planned),
    )


def narrative_validators(answered_numbers: set[int], asked_questions: Sequence[str]) -> list[Any]:
    def check_repeated_gaps(n: ReportNarrative) -> None:
        for gap in n.repeated_gaps:
            bad = set(gap.question_numbers) - answered_numbers
            if bad:
                raise ValueError(
                    f"repeated_gaps question_numbers {sorted(bad)} were not answered; "
                    f"use only {sorted(answered_numbers)}"
                )

    def check_practice_questions(n: ReportNarrative) -> None:
        for pq in n.practice_questions:
            for asked in asked_questions:
                if fuzz.ratio(pq.lower(), asked.lower()) >= 85:
                    raise ValueError(f"practice question repeats an asked question: {pq!r}")

    return [check_repeated_gaps, check_practice_questions]


class ReportEngine:
    def __init__(self, gateway: LLMGateway, registry: PromptRegistry) -> None:
        self.gateway = gateway
        self.registry = registry

    async def build(
        self,
        *,
        session_id: UUID,
        role_title: str,
        experience_level: str,
        interview_type: str,
        outcomes: Sequence[QuestionOutcome],
        planned: int,
        asked_questions: Sequence[str],
    ) -> tuple[FinalReport, int | None]:
        agg = aggregate(outcomes, planned)
        questions_payload = [
            {
                "number": o.sequence_no,
                "competency": o.competency_name,
                "category": o.category,
                "question": o.question_text,
                "score": o.score,
                "communication_score": o.communication_score,
                "strengths": o.strengths,
                "gaps": o.gaps,
                "evidence": o.evidence[:2],
            }
            for o in sorted(outcomes, key=lambda o: o.sequence_no)
        ]
        prompt = self.registry.render(
            "report.narrative",
            {
                "role_title": role_title,
                "experience_level": experience_level,
                "interview_type": interview_type,
                "overall_score": agg.overall_score,
                "category_scores_json": json.dumps(agg.category_scores),
                "competency_scores_json": json.dumps(
                    [c.model_dump(mode="json") for c in agg.competency_scores]
                ),
                "questions_json": json.dumps(questions_payload, ensure_ascii=False),
            },
        )
        result = await self.gateway.generate(
            prompt=prompt,
            schema=ReportNarrative,
            purpose=LLMPurpose.REPORT,
            validators=narrative_validators({o.sequence_no for o in outcomes}, asked_questions),
            session_id=session_id,
        )
        n = result.parsed
        report = FinalReport(
            session_id=str(session_id),
            overall_score=agg.overall_score,
            category_scores={Category(k): v for k, v in agg.category_scores.items()},
            competency_scores=agg.competency_scores,
            summary=n.summary,
            strengths=n.strengths,
            improvement_areas=n.improvement_areas,
            action_plan=n.action_plan,
            strongest_answers=agg.strongest,
            weakest_answers=agg.weakest,
            repeated_gaps=n.repeated_gaps,
            practice_questions=n.practice_questions,
            coverage=agg.coverage,
            disclaimer=DISCLAIMER,
            created_at=datetime.now(UTC).isoformat(),
        )
        return report, prompt.prompt_version_id
