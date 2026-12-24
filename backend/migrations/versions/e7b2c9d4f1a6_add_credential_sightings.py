"""add credential sightings

Revision ID: e7b2c9d4f1a6
Revises: d4a1d0f6a7b8
Create Date: 2026-12-23 16:10:00.000000+00:00

"""

import sqlalchemy as sa
from alembic import op

revision = "e7b2c9d4f1a6"
down_revision = "d4a1d0f6a7b8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "credential_sightings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("value_hash", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=60), nullable=False),
        sa.Column("scheme", sa.String(length=40), nullable=False),
        sa.Column("value_length", sa.Integer(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sighting_count", sa.Integer(), nullable=False),
        sa.Column("session_count", sa.Integer(), nullable=False),
        sa.Column("last_session_id", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_credential_sightings_value_hash"), "credential_sightings", ["value_hash"], unique=True)
    op.create_index(op.f("ix_credential_sightings_first_seen_at"), "credential_sightings", ["first_seen_at"], unique=False)
    op.create_index(op.f("ix_credential_sightings_last_seen_at"), "credential_sightings", ["last_seen_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_credential_sightings_last_seen_at"), table_name="credential_sightings")
    op.drop_index(op.f("ix_credential_sightings_first_seen_at"), table_name="credential_sightings")
    op.drop_index(op.f("ix_credential_sightings_value_hash"), table_name="credential_sightings")
    op.drop_table("credential_sightings")
