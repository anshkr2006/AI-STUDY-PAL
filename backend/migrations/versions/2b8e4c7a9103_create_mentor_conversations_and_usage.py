"""Create mentor_conversations, mentor_messages, and mentor_usage tables."""

from alembic import op
import sqlalchemy as sa

revision = "2b8e4c7a9103"
down_revision = "15a7c9e2b401"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mentor_conversations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("language_preference", sa.String(length=20), nullable=False, server_default="auto"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mentor_conversations_user_id", "mentor_conversations", ["user_id"], unique=False)
    op.create_index("ix_mentor_conversations_subject_id", "mentor_conversations", ["subject_id"], unique=False)
    op.create_index("ix_mentor_conversations_updated_at", "mentor_conversations", ["updated_at"], unique=False)

    op.create_table(
        "mentor_messages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("conversation_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="completed"),
        sa.Column("provider_used", sa.String(length=40), nullable=True),
        sa.Column("model_name", sa.String(length=80), nullable=True),
        sa.Column("ai_generated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("citations_json", sa.JSON(), nullable=True),
        sa.Column("context_disclosure_json", sa.JSON(), nullable=True),
        sa.Column("error_code", sa.String(length=40), nullable=True),
        sa.Column("error_message", sa.String(length=300), nullable=True),
        sa.Column("input_tokens_est", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens_est", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["mentor_conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mentor_messages_conversation_id", "mentor_messages", ["conversation_id"], unique=False)
    op.create_index("ix_mentor_messages_user_id", "mentor_messages", ["user_id"], unique=False)

    op.create_table(
        "mentor_usage",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("scope", sa.String(length=16), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("usage_date", sa.Date(), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("input_tokens_est", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens_est", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("scope", "user_id", "usage_date", name="uq_mentor_usage_scope_user_date"),
    )
    op.create_index("ix_mentor_usage_scope", "mentor_usage", ["scope"], unique=False)
    op.create_index("ix_mentor_usage_user_id", "mentor_usage", ["user_id"], unique=False)
    op.create_index("ix_mentor_usage_usage_date", "mentor_usage", ["usage_date"], unique=False)


def downgrade():
    op.drop_index("ix_mentor_usage_usage_date", table_name="mentor_usage")
    op.drop_index("ix_mentor_usage_user_id", table_name="mentor_usage")
    op.drop_index("ix_mentor_usage_scope", table_name="mentor_usage")
    op.drop_table("mentor_usage")

    op.drop_index("ix_mentor_messages_user_id", table_name="mentor_messages")
    op.drop_index("ix_mentor_messages_conversation_id", table_name="mentor_messages")
    op.drop_table("mentor_messages")

    op.drop_index("ix_mentor_conversations_updated_at", table_name="mentor_conversations")
    op.drop_index("ix_mentor_conversations_subject_id", table_name="mentor_conversations")
    op.drop_index("ix_mentor_conversations_user_id", table_name="mentor_conversations")
    op.drop_table("mentor_conversations")
