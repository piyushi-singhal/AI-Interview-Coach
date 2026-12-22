"""0001_initial

Revision ID: 0001_initial
Revises:
Create Date: 2026-10-06 00:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. users
    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("char_length(name) BETWEEN 1 AND 100", name="ck_users_name_len"),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
    )
    op.create_index("uq_users_email_lower", "users", [sa.text("lower(email)")], unique=True)

    # 2. prompt_versions
    op.create_table(
        "prompt_versions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("strategy", sa.Text(), nullable=False),
        sa.Column("template", sa.Text(), nullable=False),
        sa.Column("model_hint", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("version >= 1", name="ck_prompt_versions_version_pos"),
        sa.CheckConstraint(
            "strategy IN ('zero_shot','few_shot','role','structured','n/a')",
            name="ck_prompt_versions_strategy",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_prompt_versions"),
        sa.UniqueConstraint("name", "version", name="uq_prompt_versions_name_version"),
    )

    # 3. sessions
    op.create_table(
        "sessions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("experience_level", sa.Text(), nullable=False),
        sa.Column("interview_type", sa.Text(), nullable=False),
        sa.Column("difficulty", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="draft", nullable=False),
        sa.Column("completion_reason", sa.Text(), nullable=True),
        sa.Column(
            "config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("current_stage", sa.Text(), nullable=True),
        sa.Column("question_index", sa.Integer(), server_default="0", nullable=False),
        sa.Column("current_competency", sa.Text(), nullable=True),
        sa.Column("follow_up_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_follow_ups", sa.Integer(), server_default="0", nullable=False),
        sa.Column("turn_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("char_length(role) BETWEEN 2 AND 120", name="ck_sessions_role_len"),
        sa.CheckConstraint(
            "experience_level IN ('intern','junior','mid','senior','lead')",
            name="ck_sessions_exp_level",
        ),
        sa.CheckConstraint(
            "interview_type IN ('technical','behavioral','situational','mixed')",
            name="ck_sessions_interview_type",
        ),
        sa.CheckConstraint("difficulty IN ('easy','medium','hard')", name="ck_sessions_difficulty"),
        sa.CheckConstraint(
            "status IN ('draft','ready','in_progress','completed','abandoned')",
            name="ck_sessions_status",
        ),
        sa.CheckConstraint(
            "completion_reason IS NULL OR completion_reason IN ('finished','user_ended','turn_cap','error')",
            name="ck_sessions_completion_reason",
        ),
        sa.CheckConstraint(
            "current_stage IS NULL OR current_stage IN ('warmup','core','scenario','behavioral','closing')",
            name="ck_sessions_current_stage",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_sessions_user_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sessions"),
    )
    op.create_index("ix_sessions_user_created", "sessions", ["user_id", sa.text("created_at DESC")])
    op.create_index("ix_sessions_user_status", "sessions", ["user_id", "status"])

    # 4. role_profiles
    op.create_table(
        "role_profiles",
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("skills", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("responsibilities", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("competencies", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "keywords",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("raw_jd", sa.Text(), nullable=True),
        sa.Column("prompt_version_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("source IN ('jd','role_only')", name="ck_role_profiles_source"),
        sa.ForeignKeyConstraint(
            ["prompt_version_id"], ["prompt_versions.id"], name="fk_role_profiles_prompt_version_id"
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
            name="fk_role_profiles_session_id_sessions",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("session_id", name="pk_role_profiles"),
    )

    # 5. questions
    op.create_table(
        "questions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence_no", sa.Integer(), nullable=False),
        sa.Column("stage", sa.Text(), nullable=False),
        sa.Column("competency", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("difficulty", sa.Text(), nullable=False),
        sa.Column("question_type", sa.Text(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("expected_evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("follow_up_allowed", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("max_follow_ups", sa.Integer(), server_default="2", nullable=False),
        sa.Column("prompt_version_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("sequence_no >= 1", name="ck_questions_seq_pos"),
        sa.CheckConstraint(
            "stage IN ('warmup','core','scenario','behavioral')", name="ck_questions_stage"
        ),
        sa.CheckConstraint(
            "category IN ('technical','problem_solving','communication','behavioral')",
            name="ck_questions_category",
        ),
        sa.CheckConstraint(
            "difficulty IN ('easy','medium','hard')", name="ck_questions_difficulty"
        ),
        sa.CheckConstraint(
            "question_type IN ('background','technical','scenario','behavioral')",
            name="ck_questions_type",
        ),
        sa.CheckConstraint("max_follow_ups BETWEEN 0 AND 3", name="ck_questions_max_fu"),
        sa.ForeignKeyConstraint(
            ["prompt_version_id"], ["prompt_versions.id"], name="fk_questions_prompt_version_id"
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
            name="fk_questions_session_id_sessions",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_questions"),
        sa.UniqueConstraint("session_id", "sequence_no", name="uq_questions_session_seq"),
    )

    # 6. turns
    op.create_table(
        "turns",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("parent_turn_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("turn_no", sa.Integer(), nullable=False),
        sa.Column("is_follow_up", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("follow_up_index", sa.Integer(), server_default="0", nullable=False),
        sa.Column("stage", sa.Text(), nullable=False),
        sa.Column("message_type", sa.Text(), nullable=False),
        sa.Column("interviewer_text", sa.Text(), nullable=False),
        sa.Column("candidate_text", sa.Text(), nullable=True),
        sa.Column("input_mode", sa.Text(), nullable=True),
        sa.Column("stt_provider", sa.Text(), nullable=True),
        sa.Column("transcript_confidence", sa.Float(), nullable=True),
        sa.Column("answer_duration_ms", sa.Integer(), nullable=True),
        sa.Column("interviewer_prompt_version_id", sa.BigInteger(), nullable=True),
        sa.Column("interviewer_latency_ms", sa.Integer(), nullable=True),
        sa.Column(
            "asked_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("turn_no >= 1", name="ck_turns_turn_no_pos"),
        sa.CheckConstraint(
            "stage IN ('warmup','core','scenario','behavioral','closing')", name="ck_turns_stage"
        ),
        sa.CheckConstraint(
            "message_type IN ('opening','question','follow_up','closing')",
            name="ck_turns_message_type",
        ),
        sa.CheckConstraint(
            "input_mode IS NULL OR input_mode IN ('text','voice')", name="ck_turns_input_mode"
        ),
        sa.CheckConstraint(
            "transcript_confidence IS NULL OR (transcript_confidence BETWEEN 0 AND 1)",
            name="ck_turns_confidence",
        ),
        sa.CheckConstraint(
            "answer_duration_ms IS NULL OR answer_duration_ms >= 0", name="ck_turns_duration"
        ),
        sa.ForeignKeyConstraint(
            ["interviewer_prompt_version_id"],
            ["prompt_versions.id"],
            name="fk_turns_prompt_version_id",
        ),
        sa.ForeignKeyConstraint(
            ["parent_turn_id"], ["turns.id"], name="fk_turns_parent_turn_id", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["question_id"], ["questions.id"], name="fk_turns_question_id", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["session_id"], ["sessions.id"], name="fk_turns_session_id_sessions", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_turns"),
        sa.UniqueConstraint("session_id", "turn_no", name="uq_turns_session_turnno"),
    )
    op.create_index("ix_turns_session_turnno", "turns", ["session_id", "turn_no"])
    op.create_index("ix_turns_question", "turns", ["question_id"])
    # Partial unique index: at most one open turn per session
    op.create_index(
        "uq_turns_one_open_per_session",
        "turns",
        ["session_id"],
        unique=True,
        postgresql_where=sa.text("candidate_text IS NULL AND message_type <> 'closing'"),
    )

    # 7. evaluations
    op.create_table(
        "evaluations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("turn_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rubric_version", sa.Text(), nullable=False),
        sa.Column("prompt_version_id", sa.BigInteger(), nullable=False),
        sa.Column("evaluator_variant", sa.Text(), nullable=False),
        sa.Column("score", sa.SmallInteger(), nullable=False),
        sa.Column("communication_score", sa.SmallInteger(), nullable=False),
        sa.Column("score_rationale", sa.Text(), nullable=False),
        sa.Column(
            "evidence",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "strengths",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "gaps",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("suggested_improvement", sa.Text(), nullable=True),
        sa.Column("follow_up_needed", sa.Boolean(), nullable=False),
        sa.Column("follow_up_reason", sa.Text(), nullable=True),
        sa.Column(
            "flags",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("total_evidence_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("unsupported_evidence_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("evaluator_variant IN ('zero_shot','few_shot')", name="ck_eval_variant"),
        sa.CheckConstraint("score BETWEEN 1 AND 5", name="ck_eval_score"),
        sa.CheckConstraint("communication_score BETWEEN 1 AND 5", name="ck_eval_comm_score"),
        sa.ForeignKeyConstraint(
            ["prompt_version_id"], ["prompt_versions.id"], name="fk_evaluations_prompt_version_id"
        ),
        sa.ForeignKeyConstraint(
            ["question_id"], ["questions.id"], name="fk_evaluations_question_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
            name="fk_evaluations_session_id_sessions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["turn_id"], ["turns.id"], name="fk_evaluations_turn_id", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_evaluations"),
        sa.UniqueConstraint("turn_id", "prompt_version_id", name="uq_eval_turn_prompt"),
    )
    op.create_index("ix_evaluations_session", "evaluations", ["session_id"])
    op.create_index("ix_evaluations_question", "evaluations", ["question_id", "created_at"])

    # 8. reports
    op.create_table(
        "reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("overall_score", sa.Numeric(precision=3, scale=2), nullable=False),
        sa.Column("category_scores", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("competency_scores", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("strengths", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("improvement_areas", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("action_plan", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("strongest_answers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("weakest_answers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("repeated_gaps", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("practice_questions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("disclaimer", sa.Text(), nullable=False),
        sa.Column("prompt_version_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("overall_score BETWEEN 1 AND 5", name="ck_reports_score"),
        sa.ForeignKeyConstraint(
            ["prompt_version_id"], ["prompt_versions.id"], name="fk_reports_prompt_version_id"
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
            name="fk_reports_session_id_sessions",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reports"),
        sa.UniqueConstraint("session_id", name="uq_reports_session_id"),
    )

    # 9. llm_calls
    op.create_table(
        "llm_calls",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("turn_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("prompt_version_id", sa.BigInteger(), nullable=True),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("schema_valid_first_try", sa.Boolean(), nullable=False),
        sa.Column("repair_attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("network_retries", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "purpose IN ('role_analysis','blueprint','interviewer','evaluator','report','judge')",
            name="ck_llm_calls_purpose",
        ),
        sa.CheckConstraint("status IN ('ok','error')", name="ck_llm_calls_status"),
        sa.ForeignKeyConstraint(
            ["prompt_version_id"], ["prompt_versions.id"], name="fk_llm_calls_prompt_version_id"
        ),
        sa.ForeignKeyConstraint(
            ["session_id"], ["sessions.id"], name="fk_llm_calls_session_id", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["turn_id"], ["turns.id"], name="fk_llm_calls_turn_id", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_llm_calls"),
    )
    op.create_index(
        "ix_llm_calls_purpose_created", "llm_calls", ["purpose", sa.text("created_at DESC")]
    )
    op.create_index("ix_llm_calls_session", "llm_calls", ["session_id"])

    # 10. evaluation_runs
    op.create_table(
        "evaluation_runs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("prompt_versions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("evaluator_variant", sa.Text(), nullable=True),
        sa.Column("dataset_version", sa.Text(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("thresholds_passed", sa.Boolean(), nullable=True),
        sa.Column("baseline_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("git_sha", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "run_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["baseline_run_id"],
            ["evaluation_runs.id"],
            name="fk_evaluation_runs_baseline",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_evaluation_runs"),
    )
    op.create_index("ix_eval_runs_run_at", "evaluation_runs", [sa.text("run_at DESC")])

    # 11. evaluation_run_cases
    op.create_table(
        "evaluation_run_cases",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", sa.Text(), nullable=False),
        sa.Column("repeat_idx", sa.Integer(), server_default="0", nullable=False),
        sa.Column("expected", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("predicted", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("schema_valid_first_try", sa.Boolean(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("unsupported_evidence_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["run_id"], ["evaluation_runs.id"], name="fk_eval_run_cases_run_id", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_evaluation_run_cases"),
        sa.UniqueConstraint("run_id", "case_id", "repeat_idx", name="uq_eval_case_repeat"),
    )


def downgrade() -> None:
    op.drop_table("evaluation_run_cases")
    op.drop_table("evaluation_runs")
    op.drop_table("llm_calls")
    op.drop_table("reports")
    op.drop_table("evaluations")
    op.drop_table("turns")
    op.drop_table("questions")
    op.drop_table("role_profiles")
    op.drop_table("sessions")
    op.drop_table("prompt_versions")
    op.drop_table("users")
