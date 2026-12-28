"""Add guest demo session columns to users table.

Revision ID: a4d8f2c1b9e7
Revises: 9c5e2b7f31a8
Create Date: 2026-12-28 11:45:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "a4d8f2c1b9e7"
down_revision = "9c5e2b7f31a8"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("is_guest", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(
            sa.Column("guest_expires_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.create_index(batch_op.f("ix_users_is_guest"), ["is_guest"], unique=False)
        batch_op.create_index(batch_op.f("ix_users_guest_expires_at"), ["guest_expires_at"], unique=False)


def downgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_users_guest_expires_at"))
        batch_op.drop_index(batch_op.f("ix_users_is_guest"))
        batch_op.drop_column("guest_expires_at")
        batch_op.drop_column("is_guest")
