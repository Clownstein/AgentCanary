"""add client fingerprint to sessions

Revision ID: c5e8f2a9d1b7
Revises: b9d4e1f7a3c8
Create Date: 2026-12-23 18:20:00.000000+00:00

"""

import sqlalchemy as sa
from alembic import op

revision = "c5e8f2a9d1b7"
down_revision = "b9d4e1f7a3c8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sessions", sa.Column("client_fingerprint", sa.String(length=64), nullable=False, server_default=""))
    op.create_index(op.f("ix_sessions_client_fingerprint"), "sessions", ["client_fingerprint"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_sessions_client_fingerprint"), table_name="sessions")
    op.drop_column("sessions", "client_fingerprint")
