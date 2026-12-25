"""Add email verification and password reset tables and user columns.

Revision ID: 6f9a2d4c81e3
Revises: 5e8f3c1b29d4
Create Date: 2026-12-25 19:20:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "6f9a2d4c81e3"
down_revision = "5e8f3c1b29d4"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "email_verified",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            )
        )
        batch_op.add_column(
            sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "verification_required",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            )
        )
        batch_op.add_column(
            sa.Column(
                "session_version",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("1"),
            )
        )

    op.create_table(
        "pending_registrations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_pending_registrations_email"),
        "pending_registrations",
        ["email"],
        unique=True,
    )
    op.create_index(
        op.f("ix_pending_registrations_expires_at"),
        "pending_registrations",
        ["expires_at"],
        unique=False,
    )

    op.create_table(
        "email_verification_challenges",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("pending_registration_id", sa.Integer(), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("purpose", sa.String(length=40), nullable=False),
        sa.Column("challenge_nonce", sa.String(length=64), nullable=False),
        sa.Column("otp_hmac", sa.String(length=128), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(
            ["pending_registration_id"],
            ["pending_registrations.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_email_verification_challenges_created_at"),
        "email_verification_challenges",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_email_verification_challenges_email"),
        "email_verification_challenges",
        ["email"],
        unique=False,
    )
    op.create_index(
        op.f("ix_email_verification_challenges_expires_at"),
        "email_verification_challenges",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_email_verification_challenges_pending_registration_id"),
        "email_verification_challenges",
        ["pending_registration_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_email_verification_challenges_user_id"),
        "email_verification_challenges",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("purpose", sa.String(length=40), nullable=False),
        sa.Column("token_digest", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requested_ip", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_password_reset_tokens_created_at"),
        "password_reset_tokens",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_password_reset_tokens_expires_at"),
        "password_reset_tokens",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_password_reset_tokens_token_digest"),
        "password_reset_tokens",
        ["token_digest"],
        unique=True,
    )
    op.create_index(
        op.f("ix_password_reset_tokens_user_id"),
        "password_reset_tokens",
        ["user_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(op.f("ix_password_reset_tokens_user_id"), table_name="password_reset_tokens")
    op.drop_index(op.f("ix_password_reset_tokens_token_digest"), table_name="password_reset_tokens")
    op.drop_index(op.f("ix_password_reset_tokens_expires_at"), table_name="password_reset_tokens")
    op.drop_index(op.f("ix_password_reset_tokens_created_at"), table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")

    op.drop_index(
        op.f("ix_email_verification_challenges_user_id"),
        table_name="email_verification_challenges",
    )
    op.drop_index(
        op.f("ix_email_verification_challenges_pending_registration_id"),
        table_name="email_verification_challenges",
    )
    op.drop_index(
        op.f("ix_email_verification_challenges_expires_at"),
        table_name="email_verification_challenges",
    )
    op.drop_index(
        op.f("ix_email_verification_challenges_email"),
        table_name="email_verification_challenges",
    )
    op.drop_index(
        op.f("ix_email_verification_challenges_created_at"),
        table_name="email_verification_challenges",
    )
    op.drop_table("email_verification_challenges")

    op.drop_index(op.f("ix_pending_registrations_expires_at"), table_name="pending_registrations")
    op.drop_index(op.f("ix_pending_registrations_email"), table_name="pending_registrations")
    op.drop_table("pending_registrations")

    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_column("session_version")
        batch_op.drop_column("verification_required")
        batch_op.drop_column("email_verified_at")
        batch_op.drop_column("email_verified")
