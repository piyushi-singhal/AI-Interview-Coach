"""0003_candidate_profiles

Resume-aware interviews (addendum E1): saved candidate profiles, question anchors and the
candidate_profile LLM purpose. Numbered 0003 because 0002 was already taken (ADR-041).

Revision ID: 0003_candidate_profiles
Revises: 0002_eval_follow_up_focus
Create Date: 2026-12-27 00:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0003_candidate_profiles"
down_revision = "0002_eval_follow_up_focus"
branch_labels = None
depends_on = None

_OLD_PURPOSES = "'role_analysis','blueprint','interviewer','evaluator','report','judge'"
_NEW_PURPOSES = _OLD_PURPOSES + ",'candidate_profile'"


def upgrade() -> None:
    op.create_table(
        "candidate_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("source_sha256", sa.Text(), nullable=False),
        sa.Column("profile", postgresql.JSONB(), nullable=False),
        sa.Column("ungrounded_item_count", sa.Integer(), nullable=False),
        sa.Column(
            "prompt_version_id",
            sa.BigInteger(),
            sa.ForeignKey("prompt_versions.id"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("user_id", "source_sha256", name="uq_candidate_profiles_user_source"),
        sa.CheckConstraint("char_length(source_sha256) = 64", name="ck_candidate_profiles_sha"),
    )
    op.add_column("questions", sa.Column("anchor", postgresql.JSONB(), nullable=True))
    op.drop_constraint("ck_llm_calls_purpose", "llm_calls", type_="check")
    op.create_check_constraint("ck_llm_calls_purpose", "llm_calls", f"purpose IN ({_NEW_PURPOSES})")


def downgrade() -> None:
    op.execute("DELETE FROM llm_calls WHERE purpose = 'candidate_profile'")
    op.drop_constraint("ck_llm_calls_purpose", "llm_calls", type_="check")
    op.create_check_constraint("ck_llm_calls_purpose", "llm_calls", f"purpose IN ({_OLD_PURPOSES})")
    op.drop_column("questions", "anchor")
    op.drop_table("candidate_profiles")
