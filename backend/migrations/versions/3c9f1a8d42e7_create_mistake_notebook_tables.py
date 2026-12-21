"""Create mistake_records, mistake_occurrences, and mistake_retry_sessions tables.

Revision ID: 3c9f1a8d42e7
Revises: 2b8e4c7a9103
Create Date: 2026-12-21
"""

from alembic import op
import sqlalchemy as sa


revision = "3c9f1a8d42e7"
down_revision = "2b8e4c7a9103"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mistake_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=False),
        sa.Column("canonical_topic", sa.String(length=255), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("original_question_id", sa.Integer(), nullable=True),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("correct_index", sa.Integer(), nullable=False),
        sa.Column("correct_answer_text", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("source_reference", sa.JSON(), nullable=True),
        sa.Column("last_selected_index", sa.Integer(), nullable=True),
        sa.Column("last_selected_text", sa.Text(), nullable=True),
        sa.Column("mistake_count", sa.Integer(), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("successful_retry_count", sa.Integer(), nullable=False),
        sa.Column("consecutive_correct_retries", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("linked_revision_card_id", sa.Integer(), nullable=True),
        sa.Column("first_incorrect_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_incorrect_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["linked_revision_card_id"], ["revision_cards.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["original_question_id"], ["quiz_question_bank.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "subject_id", "fingerprint", name="uq_mistake_user_subject_fp"),
    )
    op.create_index(op.f("ix_mistake_records_user_id"), "mistake_records", ["user_id"], unique=False)
    op.create_index(op.f("ix_mistake_records_subject_id"), "mistake_records", ["subject_id"], unique=False)
    op.create_index(op.f("ix_mistake_records_canonical_topic"), "mistake_records", ["canonical_topic"], unique=False)
    op.create_index(op.f("ix_mistake_records_fingerprint"), "mistake_records", ["fingerprint"], unique=False)
    op.create_index(op.f("ix_mistake_records_status"), "mistake_records", ["status"], unique=False)

    op.create_table(
        "mistake_occurrences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("mistake_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("quiz_attempt_id", sa.Integer(), nullable=True),
        sa.Column("quiz_question_id", sa.Integer(), nullable=True),
        sa.Column("retry_session_id", sa.String(length=36), nullable=True),
        sa.Column("selected_index", sa.Integer(), nullable=True),
        sa.Column("selected_text", sa.Text(), nullable=True),
        sa.Column("is_correct", sa.Boolean(), nullable=False),
        sa.Column("occurrence_type", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["mistake_id"], ["mistake_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["quiz_attempt_id"], ["quiz_attempts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["quiz_question_id"], ["quiz_question_bank.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("mistake_id", "quiz_attempt_id", "occurrence_type", name="uq_mistake_occ_attempt_type"),
    )
    op.create_index(op.f("ix_mistake_occurrences_mistake_id"), "mistake_occurrences", ["mistake_id"], unique=False)
    op.create_index(op.f("ix_mistake_occurrences_user_id"), "mistake_occurrences", ["user_id"], unique=False)
    op.create_index(op.f("ix_mistake_occurrences_quiz_attempt_id"), "mistake_occurrences", ["quiz_attempt_id"], unique=False)
    op.create_index(op.f("ix_mistake_occurrences_retry_session_id"), "mistake_occurrences", ["retry_session_id"], unique=False)
    op.create_index(op.f("ix_mistake_occurrences_occurrence_type"), "mistake_occurrences", ["occurrence_type"], unique=False)

    op.create_table(
        "mistake_retry_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("mistake_id", sa.Integer(), nullable=False),
        sa.Column("shuffled_options", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("selected_slot", sa.Integer(), nullable=True),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["mistake_id"], ["mistake_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_mistake_retry_sessions_user_id"), "mistake_retry_sessions", ["user_id"], unique=False)
    op.create_index(op.f("ix_mistake_retry_sessions_mistake_id"), "mistake_retry_sessions", ["mistake_id"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_mistake_retry_sessions_mistake_id"), table_name="mistake_retry_sessions")
    op.drop_index(op.f("ix_mistake_retry_sessions_user_id"), table_name="mistake_retry_sessions")
    op.drop_table("mistake_retry_sessions")

    op.drop_index(op.f("ix_mistake_occurrences_occurrence_type"), table_name="mistake_occurrences")
    op.drop_index(op.f("ix_mistake_occurrences_retry_session_id"), table_name="mistake_occurrences")
    op.drop_index(op.f("ix_mistake_occurrences_quiz_attempt_id"), table_name="mistake_occurrences")
    op.drop_index(op.f("ix_mistake_occurrences_user_id"), table_name="mistake_occurrences")
    op.drop_index(op.f("ix_mistake_occurrences_mistake_id"), table_name="mistake_occurrences")
    op.drop_table("mistake_occurrences")

    op.drop_index(op.f("ix_mistake_records_status"), table_name="mistake_records")
    op.drop_index(op.f("ix_mistake_records_fingerprint"), table_name="mistake_records")
    op.drop_index(op.f("ix_mistake_records_canonical_topic"), table_name="mistake_records")
    op.drop_index(op.f("ix_mistake_records_subject_id"), table_name="mistake_records")
    op.drop_index(op.f("ix_mistake_records_user_id"), table_name="mistake_records")
    op.drop_table("mistake_records")
