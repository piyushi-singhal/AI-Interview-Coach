"""Pydantic models for LLM outputs and shared domain objects (Spec §9.1, §9.2).

All LLM-output models extend `StrictModel` (extra="forbid") so that schema validity
stays a meaningful metric. Cross-field rules live in `@model_validator(mode="after")`;
a violation is a validation failure and enters the gateway repair loop.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.enums import Category, Difficulty, QuestionType, Stage


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---------------------------------------------------------------- planner


class Competency(StrictModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{1,40}$")
    name: str = Field(min_length=2, max_length=80)
    category: Category
    weight: float = Field(ge=0.0, le=1.0)
    description: str = Field(min_length=5, max_length=240)


class RoleSkills(StrictModel):
    required: list[str] = Field(min_length=1, max_length=15)
    preferred: list[str] = Field(default_factory=list, max_length=15)


class RoleProfileLLM(StrictModel):
    """Exact shape the Role Analyzer LLM must return."""

    title: str = Field(min_length=2, max_length=120)
    skills: RoleSkills
    responsibilities: list[str] = Field(min_length=2, max_length=10)
    competencies: list[Competency] = Field(min_length=4, max_length=8)
    keywords: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _checks(self) -> RoleProfileLLM:
        ids = [c.id for c in self.competencies]
        if len(ids) != len(set(ids)):
            raise ValueError("competency ids must be unique")
        cats = {c.category for c in self.competencies}
        if len(cats & {Category.TECHNICAL, Category.PROBLEM_SOLVING, Category.BEHAVIORAL}) < 2:
            raise ValueError(
                "competencies must span at least 2 of: technical, problem_solving, behavioral"
            )
        return self


class RoleProfile(RoleProfileLLM):
    """Stored/returned form: LLM output + fields set by code."""

    source: Literal["jd", "role_only"]


class InterviewQuestion(StrictModel):
    question: str = Field(min_length=10, max_length=400)
    competency: str
    difficulty: Difficulty
    question_type: QuestionType
    follow_up_allowed: bool


class QuestionAnchor(StrictModel):
    """Ties a question to one item of the candidate's confirmed profile (resume)."""

    kind: Literal["project", "experience"]
    name: str = Field(min_length=1, max_length=120)


class QuestionPlanItem(InterviewQuestion):
    sequence_no: int = Field(ge=1)
    stage: Literal[Stage.WARMUP, Stage.CORE, Stage.SCENARIO, Stage.BEHAVIORAL]
    objective: str = Field(min_length=10, max_length=300)
    expected_evidence: list[str] = Field(min_length=2, max_length=6)  # EVALUATOR ONLY
    max_follow_ups: int = Field(ge=0, le=3)
    anchor: QuestionAnchor | None = None


class InterviewBlueprintLLM(StrictModel):
    items: list[QuestionPlanItem] = Field(min_length=4, max_length=12)


# ------------------------------------------------------------ interviewer


class InterviewerMessage(StrictModel):
    message: str = Field(min_length=5, max_length=1200)
    targets_gap: str | None = None


# -------------------------------------------------------------- evaluator

EvalFlagLiteral = Literal[
    "empty",
    "irrelevant",
    "prompt_injection_attempt",
    "too_short",
    "off_topic_personal",
    "clarification_request",
]

LOW_SCORE_FLAGS = {"empty", "irrelevant", "prompt_injection_attempt", "clarification_request"}


class AnswerEvaluation(StrictModel):
    score: int = Field(ge=1, le=5)
    communication_score: int = Field(ge=1, le=5)
    score_rationale: str = Field(min_length=10, max_length=400)
    evidence: list[str] = Field(default_factory=list, max_length=5)
    strengths: list[str] = Field(default_factory=list, max_length=4)
    gaps: list[str] = Field(default_factory=list, max_length=4)
    suggested_improvement: str | None = Field(default=None, max_length=400)
    follow_up_needed: bool
    follow_up_reason: str | None = Field(default=None, max_length=300)
    follow_up_focus: str | None = Field(default=None, max_length=200)
    flags: list[EvalFlagLiteral] = Field(default_factory=list)

    @model_validator(mode="after")
    def _checks(self) -> AnswerEvaluation:
        if self.follow_up_needed and not (self.follow_up_reason and self.follow_up_focus):
            raise ValueError("follow_up_needed requires follow_up_reason and follow_up_focus")
        if self.score >= 3 and len(self.evidence) < 1:
            raise ValueError("score >= 3 requires at least one verbatim evidence quote")
        if self.score >= 5 and len(self.evidence) < 2:
            raise ValueError("score 5 requires at least two verbatim evidence quotes")
        if LOW_SCORE_FLAGS & set(self.flags) and self.score > 2:
            raise ValueError(
                "empty/irrelevant/clarification_request/injection answers must score <= 2"
            )
        return self


# ----------------------------------------------------------------- report


class RepeatedGap(StrictModel):
    gap: str = Field(min_length=5, max_length=200)
    question_numbers: list[int] = Field(min_length=2)


class ReportNarrative(StrictModel):
    """Only text. All numbers are computed by code (D6)."""

    summary: str = Field(min_length=30, max_length=700)
    strengths: list[str] = Field(min_length=2, max_length=5)
    improvement_areas: list[str] = Field(min_length=2, max_length=5)
    action_plan: list[str] = Field(min_length=3, max_length=6)
    repeated_gaps: list[RepeatedGap] = Field(default_factory=list, max_length=4)
    practice_questions: list[str] = Field(min_length=3, max_length=6)


class AnswerRef(StrictModel):
    question_id: str
    question_number: int
    question: str
    score: int
    evidence: list[str]
    suggested_improvement: str | None = None


class CompetencyScore(StrictModel):
    competency: str
    name: str
    category: Category
    score: float
    n_questions: int


class Coverage(StrictModel):
    answered: int
    planned: int


class FinalReport(StrictModel):
    session_id: str
    overall_score: float
    category_scores: dict[Category, float]
    competency_scores: list[CompetencyScore]
    summary: str
    strengths: list[str]
    improvement_areas: list[str]
    action_plan: list[str]
    strongest_answers: list[AnswerRef]
    weakest_answers: list[AnswerRef]
    repeated_gaps: list[RepeatedGap]
    practice_questions: list[str]
    coverage: Coverage
    disclaimer: str
    created_at: str


# ------------------------------------------------------------------ judge


class JudgeVerdict(StrictModel):
    verdict: Literal["pass", "fail"]
    reason: str = Field(min_length=5, max_length=300)


# ------------------------------------------------------------ candidate profile


class ProfileProject(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    summary: str = Field(max_length=400)
    technologies: list[str] = Field(default_factory=list, max_length=15)
    claimed_metrics: list[str] = Field(default_factory=list, max_length=10)


class ProfileExperience(StrictModel):
    organisation: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=120)
    start: str | None = Field(default=None, max_length=40)
    end: str | None = Field(default=None, max_length=40)
    highlights: list[str] = Field(default_factory=list, max_length=5)


class CandidateProfile(StrictModel):
    """Structured resume facts. Every project name and metric must appear in the resume."""

    headline: str | None = Field(default=None, max_length=200)
    skills: list[str] = Field(default_factory=list, max_length=40)
    projects: list[ProfileProject] = Field(default_factory=list, max_length=8)
    experience: list[ProfileExperience] = Field(default_factory=list, max_length=6)
    education: list[str] = Field(default_factory=list, max_length=3)
    certifications: list[str] = Field(default_factory=list, max_length=20)


OUTPUT_SCHEMAS: dict[str, type[BaseModel]] = {
    "RoleProfileLLM": RoleProfileLLM,
    "CandidateProfile": CandidateProfile,
    "InterviewBlueprintLLM": InterviewBlueprintLLM,
    "InterviewerMessage": InterviewerMessage,
    "AnswerEvaluation": AnswerEvaluation,
    "ReportNarrative": ReportNarrative,
    "JudgeVerdict": JudgeVerdict,
}
