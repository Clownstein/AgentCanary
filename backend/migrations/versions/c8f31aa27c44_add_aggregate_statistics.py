"""add aggregate statistics

Revision ID: c8f31aa27c44
Revises: b7d42a9c1f02
Create Date: 2026-12-15 21:40:00.000000+00:00

"""

import sqlalchemy as sa
from alembic import op

revision = "c8f31aa27c44"
down_revision = "b7d42a9c1f02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "aggregate_statistics",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("metric_key", sa.String(length=160), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("period_start", "metric_key", name="uq_aggregate_daily_metric"),
    )
    op.create_index(op.f("ix_aggregate_statistics_metric_key"), "aggregate_statistics", ["metric_key"], unique=False)
    op.create_index(op.f("ix_aggregate_statistics_period_start"), "aggregate_statistics", ["period_start"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_aggregate_statistics_period_start"), table_name="aggregate_statistics")
    op.drop_index(op.f("ix_aggregate_statistics_metric_key"), table_name="aggregate_statistics")
    op.drop_table("aggregate_statistics")
