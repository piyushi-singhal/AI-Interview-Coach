"""API request/response models (Spec §9.3, §10)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import EmailStr, Field

from app.core.enums import (
    CompletionReason,
    Difficulty,
    ExperienceLevel,
    InputMode,
    InterviewType,
    MessageType,
    SessionStatus,
    Stage,
)
from app.evaluation.schemas import StrictModel


class RegisterIn(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class LoginIn(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class UserOut(StrictModel):
    id: str
    name: str
    email: str
    created_at: str | None = None


class TokenOut(StrictModel):
    user: UserOut
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class SessionConfigIn(StrictModel):
    num_questions: int = Field(default=8, ge=4, le=12)
    max_follow_ups_per_question: int = Field(default=2, ge=0, le=3)
    max_total_follow_ups: int = Field(default=5, ge=0, le=10)
    voice_enabled: bool = False
    tts_enabled: bool = False
    evaluator_variant: Literal["zero_shot", "few_shot"] | None = None
    show_live_feedback: bool = False
    candidate_profile_id: str | None = None


class SessionCreate(StrictModel):
    role: str = Field(min_length=2, max_length=120)
    experience_level: ExperienceLevel
    interview_type: InterviewType
    difficulty: Difficulty
    jd_text: str | None = Field(default=None, max_length=100_000)
    config: SessionConfigIn = SessionConfigIn()


class SessionState(StrictModel):
    current_stage: Stage | None
    question_index: int
    total_questions: int
    follow_up_count: int
    total_follow_ups: int
    turn_count: int


class OpenTurnOut(StrictModel):
    turn_id: str
    turn_no: int
    message: str
    message_type: MessageType
    stage: Stage
    question_number: int | None
    total_questions: int
    is_follow_up: bool


class SessionOut(StrictModel):
    id: str
    role: str
    experience_level: ExperienceLevel
    interview_type: InterviewType
    difficulty: Difficulty
    status: SessionStatus
    completion_reason: CompletionReason | None
    config: dict[str, Any]
    state: SessionState
    open_turn: OpenTurnOut | None
    has_report: bool
    overall_score: float | None = None
    created_at: str
    started_at: str | None
    ended_at: str | None


class SessionList(StrictModel):
    items: list[SessionOut]
    total: int


class StatusPatch(StrictModel):
    status: Literal["completed", "abandoned"]


class AnalyzeRoleIn(StrictModel):
    jd_text: str | None = Field(default=None, max_length=100_000)


class BlueprintIn(StrictModel):
    num_questions: int | None = Field(default=None, ge=4, le=12)


class TurnSubmit(StrictModel):
    turn_id: str
    candidate_text: str = Field(min_length=1, max_length=100_000)
    input_mode: InputMode = InputMode.TEXT
    stt_provider: Literal["browser", "openai"] | None = None
    transcript_confidence: float | None = Field(default=None, ge=0, le=1)
    answer_duration_ms: int | None = Field(default=None, ge=0)


class TurnResponseSession(StrictModel):
    status: SessionStatus
    completed: bool


class TurnResponse(StrictModel):
    answered_turn_id: str
    next: OpenTurnOut
    session: TurnResponseSession
    evaluation: dict[str, Any] | None = None


class TurnOut(StrictModel):
    turn_id: str
    turn_no: int
    stage: Stage
    message_type: MessageType
    is_follow_up: bool
    question_number: int | None
    interviewer_text: str
    candidate_text: str | None
    input_mode: InputMode | None
    stt_provider: str | None
    evaluation: dict[str, Any] | None


class TurnList(StrictModel):
    items: list[TurnOut]


class SpeakIn(StrictModel):
    text: str = Field(min_length=1, max_length=2000)
