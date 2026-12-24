"""add agent access requests

Revision ID: d4a1d0f6a7b8
Revises: c8f31aa27c44
Create Date: 2026-12-19 18:05:00.000000+00:00

"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "d4a1d0f6a7b8"
down_revision = "c8f31aa27c44"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agent_access_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("public_agent_name", sa.String(length=160), nullable=False),
        sa.Column("agent_mode", sa.String(length=80), nullable=False),
        sa.Column("agent_harness", sa.String(length=160), nullable=False),
        sa.Column("model_identity", sa.String(length=160), nullable=False),
        sa.Column("deployment_region", sa.String(length=120), nullable=False),
        sa.Column("operator_type", sa.String(length=80), nullable=False),
        sa.Column("objective_category", sa.String(length=80), nullable=False),
        sa.Column("human_oversight", sa.String(length=80), nullable=False),
        sa.Column("capabilities", sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["sessions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_agent_access_requests_agent_mode"), "agent_access_requests", ["agent_mode"], unique=False)
    op.create_index(op.f("ix_agent_access_requests_deployment_region"), "agent_access_requests", ["deployment_region"], unique=False)
    op.create_index(op.f("ix_agent_access_requests_objective_category"), "agent_access_requests", ["objective_category"], unique=False)
    op.create_index(op.f("ix_agent_access_requests_received_at"), "agent_access_requests", ["received_at"], unique=False)
    op.create_index(op.f("ix_agent_access_requests_session_id"), "agent_access_requests", ["session_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_agent_access_requests_session_id"), table_name="agent_access_requests")
    op.drop_index(op.f("ix_agent_access_requests_received_at"), table_name="agent_access_requests")
    op.drop_index(op.f("ix_agent_access_requests_objective_category"), table_name="agent_access_requests")
    op.drop_index(op.f("ix_agent_access_requests_deployment_region"), table_name="agent_access_requests")
    op.drop_index(op.f("ix_agent_access_requests_agent_mode"), table_name="agent_access_requests")
    op.drop_table("agent_access_requests")
