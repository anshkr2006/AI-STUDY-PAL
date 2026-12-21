"""Create adaptive_sessions and adaptive_session_items tables.

Revision ID: 4d7e2b9a15c8
Revises: 3c9f1a8d42e7
Create Date: 2026-12-21
"""

from alembic import op
import sqlalchemy as sa


revision = "4d7e2b9a15c8"
down_revision = "3c9f1a8d42e7"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "adaptive_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("focus_topic", sa.String(length=255), nullable=True),
        sa.Column("requested_count", sa.Integer(), nullable=False),
        sa.Column("actual_count", sa.Integer(), nullable=False),
        sa.Column("selected_difficulty", sa.String(length=20), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("correct_count", sa.Integer(), nullable=False),
        sa.Column("answered_count", sa.Integer(), nullable=False),
        sa.Column("newly_recorded_mistakes", sa.Integer(), nullable=False),
        sa.Column("score_percent", sa.Float(), nullable=False),
        sa.Column("topic_breakdown", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_adaptive_sessions_user_id"), "adaptive_sessions", ["user_id"], unique=False)
    op.create_index(op.f("ix_adaptive_sessions_subject_id"), "adaptive_sessions", ["subject_id"], unique=False)
    op.create_index(op.f("ix_adaptive_sessions_status"), "adaptive_sessions", ["status"], unique=False)

    op.create_table(
        "adaptive_session_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.String(length=36), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=False),
        sa.Column("canonical_topic", sa.String(length=255), nullable=False),
        sa.Column("source_question_id", sa.Integer(), nullable=True),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("correct_index", sa.Integer(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("source_reference", sa.JSON(), nullable=True),
        sa.Column("difficulty", sa.String(length=20), nullable=False),
        sa.Column("selection_reason", sa.String(length=255), nullable=False),
        sa.Column("selection_group", sa.String(length=40), nullable=False),
        sa.Column("is_concept_transfer", sa.Boolean(), nullable=False),
        sa.Column("is_identical_retry", sa.Boolean(), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("selected_index", sa.Integer(), nullable=True),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["session_id"], ["adaptive_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_question_id"], ["quiz_question_bank.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", "order_index", name="uq_adaptive_item_session_order"),
    )
    op.create_index(op.f("ix_adaptive_session_items_session_id"), "adaptive_session_items", ["session_id"], unique=False)
    op.create_index(op.f("ix_adaptive_session_items_subject_id"), "adaptive_session_items", ["subject_id"], unique=False)
    op.create_index(op.f("ix_adaptive_session_items_canonical_topic"), "adaptive_session_items", ["canonical_topic"], unique=False)
    op.create_index(op.f("ix_adaptive_session_items_fingerprint"), "adaptive_session_items", ["fingerprint"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_adaptive_session_items_fingerprint"), table_name="adaptive_session_items")
    op.drop_index(op.f("ix_adaptive_session_items_canonical_topic"), table_name="adaptive_session_items")
    op.drop_index(op.f("ix_adaptive_session_items_subject_id"), table_name="adaptive_session_items")
    op.drop_index(op.f("ix_adaptive_session_items_session_id"), table_name="adaptive_session_items")
    op.drop_table("adaptive_session_items")

    op.drop_index(op.f("ix_adaptive_sessions_status"), table_name="adaptive_sessions")
    op.drop_index(op.f("ix_adaptive_sessions_subject_id"), table_name="adaptive_sessions")
    op.drop_index(op.f("ix_adaptive_sessions_user_id"), table_name="adaptive_sessions")
    op.drop_table("adaptive_sessions")
