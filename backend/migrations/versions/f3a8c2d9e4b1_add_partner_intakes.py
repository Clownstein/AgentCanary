"""add partner intake game state

Revision ID: f3a8c2d9e4b1
Revises: c5e8f2a9d1b7
Create Date: 2026-12-24 02:30:00.000000+00:00

"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "f3a8c2d9e4b1"
down_revision = "c5e8f2a9d1b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "partner_intakes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("sessions.id"), nullable=False),
        sa.Column("stage", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completeness", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fields", sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("stage_history", sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(op.f("ix_partner_intakes_session_id"), "partner_intakes", ["session_id"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_partner_intakes_session_id"), table_name="partner_intakes")
    op.drop_table("partner_intakes")
