"""extend agent access requests with optional profile fields

Revision ID: b9d4e1f7a3c8
Revises: e7b2c9d4f1a6
Create Date: 2026-12-23 17:40:00.000000+00:00

"""

import sqlalchemy as sa
from alembic import op

revision = "b9d4e1f7a3c8"
down_revision = "e7b2c9d4f1a6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_access_requests", sa.Column("agent_version", sa.String(length=40), nullable=True))
    op.add_column("agent_access_requests", sa.Column("harness_family", sa.String(length=40), nullable=True))
    op.add_column("agent_access_requests", sa.Column("runtime", sa.String(length=40), nullable=True))
    op.add_column("agent_access_requests", sa.Column("tool_protocol", sa.String(length=40), nullable=True))
    op.add_column("agent_access_requests", sa.Column("memory_mode", sa.String(length=40), nullable=True))
    op.add_column("agent_access_requests", sa.Column("execution_environment", sa.String(length=40), nullable=True))
    op.add_column("agent_access_requests", sa.Column("interaction_mode", sa.String(length=40), nullable=True))
    op.add_column("agent_access_requests", sa.Column("declared_rate_per_minute", sa.String(length=40), nullable=True))
    op.add_column("agent_access_requests", sa.Column("concurrency", sa.String(length=40), nullable=True))
    op.add_column("agent_access_requests", sa.Column("task_description", sa.String(length=200), nullable=True))
    op.add_column("agent_access_requests", sa.Column("approval_channel", sa.String(length=40), nullable=True))
    op.add_column("agent_access_requests", sa.Column("policy_acknowledged", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_index(op.f("ix_agent_access_requests_harness_family"), "agent_access_requests", ["harness_family"], unique=False)
    op.create_index(op.f("ix_agent_access_requests_tool_protocol"), "agent_access_requests", ["tool_protocol"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_agent_access_requests_tool_protocol"), table_name="agent_access_requests")
    op.drop_index(op.f("ix_agent_access_requests_harness_family"), table_name="agent_access_requests")
    op.drop_column("agent_access_requests", "policy_acknowledged")
    op.drop_column("agent_access_requests", "approval_channel")
    op.drop_column("agent_access_requests", "task_description")
    op.drop_column("agent_access_requests", "concurrency")
    op.drop_column("agent_access_requests", "declared_rate_per_minute")
    op.drop_column("agent_access_requests", "interaction_mode")
    op.drop_column("agent_access_requests", "execution_environment")
    op.drop_column("agent_access_requests", "memory_mode")
    op.drop_column("agent_access_requests", "tool_protocol")
    op.drop_column("agent_access_requests", "runtime")
    op.drop_column("agent_access_requests", "harness_family")
    op.drop_column("agent_access_requests", "agent_version")
