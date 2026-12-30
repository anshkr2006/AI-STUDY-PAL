"""Add email_daily_budgets table for persistent daily email quota enforcement.

Revision ID: b5e9a3d2c4f8
Revises: a4d8f2c1b9e7
Create Date: 2026-12-30 19:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "b5e9a3d2c4f8"
down_revision = "a4d8f2c1b9e7"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "email_daily_budgets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("budget_date", sa.Date(), nullable=False),
        sa.Column("total_sent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("signup_sent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("security_sent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("budget_date", name="uq_email_daily_budgets_date"),
    )
    op.create_index(
        op.f("ix_email_daily_budgets_budget_date"),
        "email_daily_budgets",
        ["budget_date"],
        unique=True,
    )


def downgrade():
    op.drop_index(op.f("ix_email_daily_budgets_budget_date"), table_name="email_daily_budgets")
    op.drop_table("email_daily_budgets")
