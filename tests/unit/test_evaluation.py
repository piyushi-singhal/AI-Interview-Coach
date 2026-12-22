"""Grounding, evaluator policies, schema repair, aggregation and narrative validators."""

from dataclasses import dataclass
from typing import Any

import pytest
from pydantic import ValidationError

from app.core.enums import LLMPurpose, Provider
from app.core.errors import LLMSchemaFailureError
from app.core.llm_gateway import FakeLLMProvider, LLMGateway, RenderedPrompt
from app.evaluation.evaluator import EvaluationEngine, EvaluatorContext, ThreadTurn
from app.evaluation.grounding import ground_evidence, is_grounded
from app.evaluation.report import (
    QuestionOutcome,
    aggregate,
    narrative_validators,
    select_final_evaluation,
)
from app.evaluation.schemas import AnswerEvaluation, ReportNarrative
from app.prompts.registry import PromptRegistry

ANSWER = "I measured recall at five on a labelled set of 120 support tickets and compared it to the BM25 baseline."


@pytest.fixture(scope="module")
def reg() -> PromptRegistry:
    r = PromptRegistry()
    r.load()
    return r


def ctx(answer: str = ANSWER, prior: list[ThreadTurn] | None = None) -> EvaluatorContext:
    return EvaluatorContext(
        role_title="LLM Engineer",
        experience_level="mid",
        difficulty="medium",
        category="technical",
        competency_name="RAG Evaluation",
        competency_description="Measures retrieval quality",
        objective="Reveal how retrieval quality was measured.",
        expected_evidence=["names a metric", "describes a test set"],
        thread_questions=["How did you evaluate retrieval?"],
        prior_answers=prior or [],
        candidate_answer=answer,
    )


def ev(**over: Any) -> dict[str, Any]:
    base = {
        "score": 4,
        "communication_score": 4,
        "score_rationale": "Names a metric and a test set.",
        "evidence": ["measured recall at five on a labelled set"],
        "strengths": ["Concrete metric"],
        "gaps": [],
        "suggested_improvement": None,
        "follow_up_needed": False,
        "follow_up_reason": None,
        "follow_up_focus": None,
        "flags": [],
    }
    return {**base, **over}


# ---------------------------------------------------------------- grounding


def test_grounding_exact_quote() -> None:
    assert is_grounded("measured recall at five", [ANSWER])


def test_grounding_whitespace_and_case_drift() -> None:
    assert is_grounded("MEASURED   recall at\nfive", [ANSWER])


def test_grounding_curly_quotes() -> None:
    assert is_grounded("I’m confident it’s right", ["I'm confident it's right and tested"])


def test_grounding_rejects_fabricated_quote() -> None:
    assert not is_grounded("we reduced latency by forty percent with caching", [ANSWER])


def test_grounding_rejects_paraphrase() -> None:
    assert not is_grounded("evaluated retrieval using a precision metric on many tickets", [ANSWER])


def test_grounding_rejects_too_short_quote() -> None:
    assert not is_grounded("recall", [ANSWER])


def test_grounding_counts() -> None:
    res = ground_evidence(["measured recall at five", "totally invented sentence here"], [ANSWER])
    assert (res.total, res.unsupported, res.grounded) == (2, 1, ["measured recall at five"])


# -------------------------------------------------------- schema validators


def test_answer_evaluation_validators() -> None:
    AnswerEvaluation.model_validate(ev())
    with pytest.raises(ValidationError, match="follow_up_reason"):
        AnswerEvaluation.model_validate(ev(follow_up_needed=True))
    with pytest.raises(ValidationError, match="at least one"):
        AnswerEvaluation.model_validate(ev(evidence=[]))
    with pytest.raises(ValidationError, match="two verbatim"):
        AnswerEvaluation.model_validate(ev(score=5))
    with pytest.raises(ValidationError, match="must score <= 2"):
        AnswerEvaluation.model_validate(ev(flags=["prompt_injection_attempt"]))
    with pytest.raises(ValidationError):
        AnswerEvaluation.model_validate({**ev(), "unexpected": 1})


# ---------------------------------------------------------------- engine


async def test_empty_answer_makes_no_llm_call(reg: PromptRegistry) -> None:
    fake = FakeLLMProvider()
    engine = EvaluationEngine(LLMGateway(providers={Provider.FAKE: fake}), reg)
    result = await engine.evaluate(ctx(answer=" ?!... "), "few_shot")
    assert fake.calls == []
    assert result.evaluation.score == 1 and result.evaluation.flags == ["empty"]


async def test_ungrounded_evidence_recall_then_cap(reg: PromptRegistry) -> None:
    fabricated = ev(evidence=["we cut costs by ninety percent with sharding"])
    fake = FakeLLMProvider({"evaluator.zero_shot": [fabricated, fabricated]})
    engine = EvaluationEngine(LLMGateway(providers={Provider.FAKE: fake}), reg)
    result = await engine.evaluate(ctx(), "zero_shot")
    assert len(fake.calls) == 2  # one grounding re-call
    assert result.evaluation.score == 2
    assert "ungrounded_evidence" in result.evaluation.flags
    assert result.evaluation.score_rationale.endswith("[score capped: no verifiable evidence]")
    assert result.evaluation.evidence == []
    assert result.unsupported_evidence_count == 1


async def test_grounding_recall_can_recover(reg: PromptRegistry) -> None:
    fabricated = ev(evidence=["we cut costs by ninety percent with sharding"])
    fake = FakeLLMProvider({"evaluator.zero_shot": [fabricated, ev()]})
    engine = EvaluationEngine(LLMGateway(providers={Provider.FAKE: fake}), reg)
    result = await engine.evaluate(ctx(), "zero_shot")
    assert result.evaluation.score == 4 and result.evaluation.evidence


async def test_raw_mode_measures_unsupported_without_recall(reg: PromptRegistry) -> None:
    fabricated = ev(
        evidence=["we cut costs by ninety percent with sharding", "measured recall at five"]
    )
    fake = FakeLLMProvider({"evaluator.zero_shot": [fabricated]})
    engine = EvaluationEngine(LLMGateway(providers={Provider.FAKE: fake}), reg)
    result = await engine.evaluate(ctx(), "zero_shot", repair_grounding=False)
    assert len(fake.calls) == 1
    assert (result.total_evidence_count, result.unsupported_evidence_count) == (2, 1)
    assert result.evaluation.score == 4


async def test_evidence_from_prior_thread_answer_is_grounded(reg: PromptRegistry) -> None:
    prior = [
        ThreadTurn(
            "How did you evaluate retrieval?", "We used a holdout set of 300 queries from logs."
        )
    ]
    out = ev(evidence=["holdout set of 300 queries"])
    fake = FakeLLMProvider({"evaluator.few_shot": [out]})
    engine = EvaluationEngine(LLMGateway(providers={Provider.FAKE: fake}), reg)
    result = await engine.evaluate(ctx(answer="And we tracked it weekly.", prior=prior), "few_shot")
    assert result.evaluation.evidence == ["holdout set of 300 queries"]


async def test_few_shot_variant_injects_category_examples(reg: PromptRegistry) -> None:
    fake = FakeLLMProvider()
    engine = EvaluationEngine(LLMGateway(providers={Provider.FAKE: fake}), reg)
    await engine.evaluate(ctx(), "few_shot")
    name, variables = fake.calls[0]
    assert name == "evaluator.few_shot"
    assert len(variables["examples"]) == 3
    assert all(e["category"] == "technical" for e in variables["examples"])


def _prompt() -> RenderedPrompt:
    return RenderedPrompt("evaluator.zero_shot", 1, None, "sys", "user", {})


async def test_repair_loop_recovers_from_invalid_json() -> None:
    fake = FakeLLMProvider({"evaluator.zero_shot": ["not json {", ev()]})
    gw = LLMGateway(providers={Provider.FAKE: fake})
    result = await gw.generate(
        prompt=_prompt(), schema=AnswerEvaluation, purpose=LLMPurpose.EVALUATOR
    )
    assert result.parsed.score == 4
    assert result.schema_valid_first_try is False and result.repair_attempts == 1


async def test_repair_loop_unrecoverable_raises_502() -> None:
    fake = FakeLLMProvider({"evaluator.zero_shot": ["{}", "{}", "{}"]})
    gw = LLMGateway(providers={Provider.FAKE: fake})
    with pytest.raises(LLMSchemaFailureError) as exc:
        await gw.generate(prompt=_prompt(), schema=AnswerEvaluation, purpose=LLMPurpose.EVALUATOR)
    assert exc.value.http_status == 502


async def test_markdown_fences_are_stripped() -> None:
    import json

    fake = FakeLLMProvider({"evaluator.zero_shot": ["```json\n" + json.dumps(ev()) + "\n```"]})
    gw = LLMGateway(providers={Provider.FAKE: fake})
    result = await gw.generate(
        prompt=_prompt(), schema=AnswerEvaluation, purpose=LLMPurpose.EVALUATOR
    )
    assert result.schema_valid_first_try


# ------------------------------------------------------------ aggregation


def qo(seq: int, comp: str, cat: str, score: int, comm: int, **kw: Any) -> QuestionOutcome:
    return QuestionOutcome(
        question_id=f"q{seq}",
        sequence_no=seq,
        competency=comp,
        competency_name=comp.title(),
        category=cat,
        question_text=f"Question {seq}",
        score=score,
        communication_score=comm,
        **kw,
    )


def test_aggregation_hand_computed() -> None:
    outcomes = [
        qo(1, "python", "technical", 4, 4),
        qo(2, "python", "technical", 2, 3),
        qo(3, "debugging", "problem_solving", 5, 5, evidence=["a quote here"]),
        qo(4, "ownership", "behavioral", 3, 2),
    ]
    agg = aggregate(outcomes, planned=6)
    # technical 3.0, problem_solving 5.0, behavioral 3.0, communication (4+3+5+2)/4 = 3.5
    assert agg.category_scores == {
        "technical": 3.0,
        "problem_solving": 5.0,
        "behavioral": 3.0,
        "communication": 3.5,
    }
    # (0.35*3 + 0.25*5 + 0.20*3 + 0.20*3.5) / 1.0 = 3.6
    assert agg.overall_score == 3.6
    assert {c.competency: c.score for c in agg.competency_scores} == {
        "python": 3.0,
        "debugging": 5.0,
        "ownership": 3.0,
    }
    assert [a.question_number for a in agg.strongest] == [3, 1]
    assert [a.question_number for a in agg.weakest] == [2, 4]
    assert agg.strongest[0].evidence == ["a quote here"]
    assert (agg.coverage.answered, agg.coverage.planned) == (4, 6)


def test_aggregation_renormalises_over_assessed_categories() -> None:
    agg = aggregate([qo(1, "python", "technical", 4, 2)], planned=8)
    # technical 4 (w .35), communication 2 (w .20) => (1.4 + 0.4) / 0.55 = 3.2727...
    assert agg.category_scores == {"technical": 4.0, "communication": 2.0}
    assert agg.overall_score == 3.27
    assert agg.weakest == []


@dataclass
class _Ev:
    flags: list[str]
    tag: str


def test_final_evaluation_excludes_clarification() -> None:
    thread = [_Ev([], "first"), _Ev(["clarification_request"], "clarify")]
    assert select_final_evaluation(thread).tag == "first"  # type: ignore[union-attr]
    assert select_final_evaluation([_Ev(["clarification_request"], "only")]).tag == "only"  # type: ignore[union-attr]
    assert select_final_evaluation([]) is None


def _narrative(**over: Any) -> ReportNarrative:
    base = {
        "summary": "You completed a practice interview; this is a practice signal only.",
        "strengths": ["Q1 concrete", "Q2 clear"],
        "improvement_areas": ["Q3 validation", "Q4 ownership"],
        "action_plan": ["a", "b", "c"],
        "repeated_gaps": [],
        "practice_questions": [
            "How would you design a cache?",
            "What is your testing strategy?",
            "How do you debug latency?",
        ],
    }
    return ReportNarrative.model_validate({**base, **over})


def test_narrative_validators() -> None:
    gaps_check, practice_check = narrative_validators({1, 2}, ["How would you design a cache?"])
    gaps_check(_narrative(repeated_gaps=[{"gap": "no validation", "question_numbers": [1, 2]}]))
    with pytest.raises(ValueError, match="not answered"):
        gaps_check(_narrative(repeated_gaps=[{"gap": "no validation", "question_numbers": [1, 7]}]))
    with pytest.raises(ValueError, match="repeats an asked question"):
        practice_check(_narrative())
