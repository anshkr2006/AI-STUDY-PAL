"""Add pending_storage_deletions table for restart-safe cloud file cleanup.

Revision ID: c7e2b9a4d1f0
Revises: b5e9a3d2c4f8
Create Date: 2026-12-31 11:45:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "c7e2b9a4d1f0"
down_revision = "b5e9a3d2c4f8"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "pending_storage_deletions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("storage_backend", sa.String(length=32), nullable=False),
        sa.Column("object_key", sa.String(length=512), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_pending_storage_deletions_object_key"),
        "pending_storage_deletions",
        ["object_key"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        op.f("ix_pending_storage_deletions_object_key"),
        table_name="pending_storage_deletions",
    )
    op.drop_table("pending_storage_deletions")
