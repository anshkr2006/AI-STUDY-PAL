"""Add avatar_filename and avatar_updated_at to users table.

Revision ID: 8b4d1f6a20c9
Revises: 7a3c9e5d10f2
Create Date: 2026-12-25 21:25:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "8b4d1f6a20c9"
down_revision = "7a3c9e5d10f2"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(sa.Column("avatar_filename", sa.String(length=255), nullable=True))
        batch_op.add_column(
            sa.Column("avatar_updated_at", sa.DateTime(timezone=True), nullable=True)
        )


def downgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_column("avatar_updated_at")
        batch_op.drop_column("avatar_filename")
