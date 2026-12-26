"""add auth_sessions table for active session management

Revision ID: 9c5e2b7f31a8
Revises: 8b4d1f6a20c9
Create Date: 2026-12-26 11:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "9c5e2b7f31a8"
down_revision = "8b4d1f6a20c9"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("public_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("credential_digest", sa.String(length=128), nullable=False),
        sa.Column(
            "browser_name",
            sa.String(length=64),
            nullable=False,
            server_default="Unknown browser",
        ),
        sa.Column(
            "os_name",
            sa.String(length=64),
            nullable=False,
            server_default="Unknown OS",
        ),
        sa.Column(
            "device_category",
            sa.String(length=24),
            nullable=False,
            server_default="desktop",
        ),
        sa.Column(
            "auth_method",
            sa.String(length=32),
            nullable=False,
            server_default="password",
        ),
        sa.Column(
            "is_remembered",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("auth_sessions", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_auth_sessions_public_id"), ["public_id"], unique=True)
        batch_op.create_index(batch_op.f("ix_auth_sessions_user_id"), ["user_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_auth_sessions_created_at"), ["created_at"], unique=False)
        batch_op.create_index(batch_op.f("ix_auth_sessions_last_activity_at"), ["last_activity_at"], unique=False)
        batch_op.create_index(batch_op.f("ix_auth_sessions_expires_at"), ["expires_at"], unique=False)
        batch_op.create_index(batch_op.f("ix_auth_sessions_revoked_at"), ["revoked_at"], unique=False)


def downgrade():
    with op.batch_alter_table("auth_sessions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_auth_sessions_revoked_at"))
        batch_op.drop_index(batch_op.f("ix_auth_sessions_expires_at"))
        batch_op.drop_index(batch_op.f("ix_auth_sessions_last_activity_at"))
        batch_op.drop_index(batch_op.f("ix_auth_sessions_created_at"))
        batch_op.drop_index(batch_op.f("ix_auth_sessions_user_id"))
        batch_op.drop_index(batch_op.f("ix_auth_sessions_public_id"))

    op.drop_table("auth_sessions")
