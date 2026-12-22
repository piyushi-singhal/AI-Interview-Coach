"""0002_eval_follow_up_focus

Persist the candidate-safe follow_up_focus so a resumed POST /turns (D13) can generate
the same follow-up without re-running the evaluator. See docs/DECISIONS.md ADR-023.

Revision ID: 0002_eval_follow_up_focus
Revises: 0001_initial
Create Date: 2026-12-22 00:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

revision = "0002_eval_follow_up_focus"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("evaluations", sa.Column("follow_up_focus", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("evaluations", "follow_up_focus")
