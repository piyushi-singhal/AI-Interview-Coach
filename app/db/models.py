import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("char_length(name) BETWEEN 1 AND 100", name="ck_users_name_len"),
        Index("uq_users_email_lower", func.lower(email), unique=True),
    )

    sessions: Mapped[list["Session"]] = relationship(
        "Session", back_populates="user", cascade="all, delete-orphan"
    )


class PromptVersion(Base):
    __tablename__ = "prompt_versions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    strategy: Mapped[str] = mapped_column(Text, nullable=False)
    template: Mapped[str] = mapped_column(Text, nullable=False)
    model_hint: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_prompt_versions_version_pos"),
        CheckConstraint(
            "strategy IN ('zero_shot','few_shot','role','structured','n/a')",
            name="ck_prompt_versions_strategy",
        ),
        UniqueConstraint("name", "version", name="uq_prompt_versions_name_version"),
    )


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(Text, nullable=False)
    experience_level: Mapped[str] = mapped_column(Text, nullable=False)
    interview_type: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="draft")
    completion_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    config: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    current_stage: Mapped[str | None] = mapped_column(Text, nullable=True)
    question_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_competency: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_follow_ups: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    turn_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        CheckConstraint("char_length(role) BETWEEN 2 AND 120", name="ck_sessions_role_len"),
        CheckConstraint(
            "experience_level IN ('intern','junior','mid','senior','lead')",
            name="ck_sessions_exp_level",
        ),
        CheckConstraint(
            "interview_type IN ('technical','behavioral','situational','mixed')",
            name="ck_sessions_interview_type",
        ),
        CheckConstraint("difficulty IN ('easy','medium','hard')", name="ck_sessions_difficulty"),
        CheckConstraint(
            "status IN ('draft','ready','in_progress','completed','abandoned')",
            name="ck_sessions_status",
        ),
        CheckConstraint(
            "completion_reason IS NULL OR completion_reason IN ('finished','user_ended','turn_cap','error')",
            name="ck_sessions_completion_reason",
        ),
        CheckConstraint(
            "current_stage IS NULL OR current_stage IN ('warmup','core','scenario','behavioral','closing')",
            name="ck_sessions_current_stage",
        ),
        Index("ix_sessions_user_created", "user_id", created_at.desc()),
        Index("ix_sessions_user_status", "user_id", "status"),
    )

    user: Mapped["User"] = relationship("User", back_populates="sessions")
    role_profile: Mapped["RoleProfile | None"] = relationship(
        "RoleProfile", back_populates="session", uselist=False, cascade="all, delete-orphan"
    )
    questions: Mapped[list["Question"]] = relationship(
        "Question",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="Question.sequence_no",
    )
    turns: Mapped[list["Turn"]] = relationship(
        "Turn", back_populates="session", cascade="all, delete-orphan", order_by="Turn.turn_no"
    )
    evaluations: Mapped[list["Evaluation"]] = relationship(
        "Evaluation", back_populates="session", cascade="all, delete-orphan"
    )
    report: Mapped["Report | None"] = relationship(
        "Report", back_populates="session", uselist=False, cascade="all, delete-orphan"
    )


class CandidateProfileRecord(Base):
    """A user's confirmed resume profile. The raw resume text is never stored (R8)."""

    __tablename__ = "candidate_profiles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    label: Mapped[str] = mapped_column(Text, nullable=False)
    source_sha256: Mapped[str] = mapped_column(Text, nullable=False)
    profile: Mapped[dict] = mapped_column(JSONB, nullable=False)
    ungrounded_item_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    prompt_version_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("prompt_versions.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("user_id", "source_sha256", name="uq_candidate_profiles_user_source"),
        CheckConstraint("char_length(source_sha256) = 64", name="ck_candidate_profiles_sha"),
    )


class RoleProfile(Base):
    __tablename__ = "role_profiles"

    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sessions.id", ondelete="CASCADE"), primary_key=True
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    skills: Mapped[dict] = mapped_column(JSONB, nullable=False)
    responsibilities: Mapped[list] = mapped_column(JSONB, nullable=False)
    competencies: Mapped[list] = mapped_column(JSONB, nullable=False)
    keywords: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    raw_jd: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_version_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("prompt_versions.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        CheckConstraint("source IN ('jd','role_only')", name="ck_role_profiles_source"),
    )

    session: Mapped["Session"] = relationship("Session", back_populates="role_profile")


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    sequence_no: Mapped[int] = mapped_column(Integer, nullable=False)
    stage: Mapped[str] = mapped_column(Text, nullable=False)
    competency: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[str] = mapped_column(Text, nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    expected_evidence: Mapped[list] = mapped_column(JSONB, nullable=False)
    follow_up_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    max_follow_ups: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    anchor: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    prompt_version_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("prompt_versions.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        CheckConstraint("sequence_no >= 1", name="ck_questions_seq_pos"),
        CheckConstraint(
            "stage IN ('warmup','core','scenario','behavioral')", name="ck_questions_stage"
        ),
        CheckConstraint(
            "category IN ('technical','problem_solving','communication','behavioral')",
            name="ck_questions_category",
        ),
        CheckConstraint("difficulty IN ('easy','medium','hard')", name="ck_questions_difficulty"),
        CheckConstraint(
            "question_type IN ('background','technical','scenario','behavioral')",
            name="ck_questions_type",
        ),
        CheckConstraint("max_follow_ups BETWEEN 0 AND 3", name="ck_questions_max_fu"),
        UniqueConstraint("session_id", "sequence_no", name="uq_questions_session_seq"),
    )

    session: Mapped["Session"] = relationship("Session", back_populates="questions")
    turns: Mapped[list["Turn"]] = relationship("Turn", back_populates="question")


class Turn(Base):
    __tablename__ = "turns"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("questions.id", ondelete="SET NULL"), nullable=True
    )
    parent_turn_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("turns.id", ondelete="SET NULL"), nullable=True
    )
    turn_no: Mapped[int] = mapped_column(Integer, nullable=False)
    is_follow_up: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    follow_up_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stage: Mapped[str] = mapped_column(Text, nullable=False)
    message_type: Mapped[str] = mapped_column(Text, nullable=False)
    interviewer_text: Mapped[str] = mapped_column(Text, nullable=False)
    candidate_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_mode: Mapped[str | None] = mapped_column(Text, nullable=True)
    stt_provider: Mapped[str | None] = mapped_column(Text, nullable=True)
    transcript_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    answer_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    interviewer_prompt_version_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("prompt_versions.id"), nullable=True
    )
    interviewer_latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    asked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("turn_no >= 1", name="ck_turns_turn_no_pos"),
        CheckConstraint(
            "stage IN ('warmup','core','scenario','behavioral','closing')",
            name="ck_turns_stage",
        ),
        CheckConstraint(
            "message_type IN ('opening','question','follow_up','closing')",
            name="ck_turns_message_type",
        ),
        CheckConstraint(
            "input_mode IS NULL OR input_mode IN ('text','voice')",
            name="ck_turns_input_mode",
        ),
        CheckConstraint(
            "transcript_confidence IS NULL OR (transcript_confidence BETWEEN 0 AND 1)",
            name="ck_turns_confidence",
        ),
        CheckConstraint(
            "answer_duration_ms IS NULL OR answer_duration_ms >= 0",
            name="ck_turns_duration",
        ),
        UniqueConstraint("session_id", "turn_no", name="uq_turns_session_turnno"),
        Index("ix_turns_session_turnno", "session_id", "turn_no"),
        Index("ix_turns_question", "question_id"),
        # Enforces at most ONE open turn per session at DB level
        Index(
            "uq_turns_one_open_per_session",
            "session_id",
            unique=True,
            postgresql_where=(candidate_text.is_(None) & (message_type != "closing")),
        ),
    )

    session: Mapped["Session"] = relationship("Session", back_populates="turns")
    question: Mapped["Question | None"] = relationship("Question", back_populates="turns")
    evaluations: Mapped[list["Evaluation"]] = relationship(
        "Evaluation", back_populates="turn", cascade="all, delete-orphan"
    )


class Evaluation(Base):
    __tablename__ = "evaluations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    turn_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("turns.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    rubric_version: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("prompt_versions.id"), nullable=False
    )
    evaluator_variant: Mapped[str] = mapped_column(Text, nullable=False)
    score: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    communication_score: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    score_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    strengths: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    gaps: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    suggested_improvement: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up_needed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    follow_up_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up_focus: Mapped[str | None] = mapped_column(Text, nullable=True)
    flags: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    total_evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unsupported_evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        CheckConstraint("evaluator_variant IN ('zero_shot','few_shot')", name="ck_eval_variant"),
        CheckConstraint("score BETWEEN 1 AND 5", name="ck_eval_score"),
        CheckConstraint("communication_score BETWEEN 1 AND 5", name="ck_eval_comm_score"),
        UniqueConstraint("turn_id", "prompt_version_id", name="uq_eval_turn_prompt"),
        Index("ix_evaluations_session", "session_id"),
        Index("ix_evaluations_question", "question_id", "created_at"),
    )

    turn: Mapped["Turn"] = relationship("Turn", back_populates="evaluations")
    session: Mapped["Session"] = relationship("Session", back_populates="evaluations")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sessions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    overall_score: Mapped[float] = mapped_column(Numeric(3, 2), nullable=False)
    category_scores: Mapped[dict] = mapped_column(JSONB, nullable=False)
    competency_scores: Mapped[list] = mapped_column(JSONB, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    strengths: Mapped[list] = mapped_column(JSONB, nullable=False)
    improvement_areas: Mapped[list] = mapped_column(JSONB, nullable=False)
    action_plan: Mapped[list] = mapped_column(JSONB, nullable=False)
    strongest_answers: Mapped[list] = mapped_column(JSONB, nullable=False)
    weakest_answers: Mapped[list] = mapped_column(JSONB, nullable=False)
    repeated_gaps: Mapped[list] = mapped_column(JSONB, nullable=False)
    practice_questions: Mapped[list] = mapped_column(JSONB, nullable=False)
    disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("prompt_versions.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (CheckConstraint("overall_score BETWEEN 1 AND 5", name="ck_reports_score"),)

    session: Mapped["Session"] = relationship("Session", back_populates="report")


class LLMCall(Base):
    __tablename__ = "llm_calls"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True
    )
    turn_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("turns.id", ondelete="SET NULL"), nullable=True
    )
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("prompt_versions.id"), nullable=True
    )
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    schema_valid_first_try: Mapped[bool] = mapped_column(Boolean, nullable=False)
    repair_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    network_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "purpose IN ('role_analysis','blueprint','interviewer','evaluator','report','judge',"
            "'candidate_profile')",
            name="ck_llm_calls_purpose",
        ),
        CheckConstraint("status IN ('ok','error')", name="ck_llm_calls_status"),
        Index("ix_llm_calls_purpose_created", "purpose", created_at.desc()),
        Index("ix_llm_calls_session", "session_id"),
    )


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    prompt_versions: Mapped[dict] = mapped_column(JSONB, nullable=False)
    evaluator_variant: Mapped[str | None] = mapped_column(Text, nullable=True)
    dataset_version: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    metrics: Mapped[dict] = mapped_column(JSONB, nullable=False)
    thresholds_passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    baseline_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evaluation_runs.id", ondelete="SET NULL"), nullable=True
    )
    git_sha: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    run_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (Index("ix_eval_runs_run_at", run_at.desc()),)


class EvaluationRunCase(Base):
    __tablename__ = "evaluation_run_cases"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evaluation_runs.id", ondelete="CASCADE"), nullable=False
    )
    case_id: Mapped[str] = mapped_column(Text, nullable=False)
    repeat_idx: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    expected: Mapped[dict] = mapped_column(JSONB, nullable=False)
    predicted: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    schema_valid_first_try: Mapped[bool] = mapped_column(Boolean, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unsupported_evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("run_id", "case_id", "repeat_idx", name="uq_eval_case_repeat"),
    )
