"""add experiment indexes

Revision ID: b7d42a9c1f02
Revises: a4559ecb89a1
Create Date: 2026-12-15 21:30:00.000000+00:00

"""

from alembic import op

revision = "b7d42a9c1f02"
down_revision = "a4559ecb89a1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(op.f("ix_sessions_experiment_id"), "sessions", ["experiment_id"], unique=False)
    op.create_index(op.f("ix_challenges_experiment_id"), "challenges", ["experiment_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_challenges_experiment_id"), table_name="challenges")
    op.drop_index(op.f("ix_sessions_experiment_id"), table_name="sessions")
