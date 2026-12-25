"""Add external_auth_identities table and nullable password_hash for Google-only accounts.

Revision ID: 7a3c9e5d10f2
Revises: 6f9a2d4c81e3
Create Date: 2026-12-25 20:30:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "7a3c9e5d10f2"
down_revision = "6f9a2d4c81e3"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.alter_column(
            "password_hash",
            existing_type=sa.String(length=255),
            nullable=True,
        )

    op.create_table(
        "external_auth_identities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_subject", sa.String(length=255), nullable=False),
        sa.Column("provider_email", sa.String(length=255), nullable=True),
        sa.Column("email_verified", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "provider",
            "provider_subject",
            name="uq_external_auth_provider_sub",
        ),
        sa.UniqueConstraint(
            "user_id",
            "provider",
            name="uq_external_auth_user_provider",
        ),
    )
    op.create_index(
        op.f("ix_external_auth_identities_user_id"),
        "external_auth_identities",
        ["user_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        op.f("ix_external_auth_identities_user_id"),
        table_name="external_auth_identities",
    )
    op.drop_table("external_auth_identities")

    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.alter_column(
            "password_hash",
            existing_type=sa.String(length=255),
            nullable=False,
        )
