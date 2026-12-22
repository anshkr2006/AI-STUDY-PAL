"""Create mock_exams, mock_exam_sections, mock_exam_questions, mock_exam_attempts, and mock_exam_responses tables.

Revision ID: 5e8f3c1b29d4
Revises: 4d7e2b9a15c8
Create Date: 2026-12-22 09:50:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "5e8f3c1b29d4"
down_revision = "4d7e2b9a15c8"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mock_exams",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("subject_name_snapshot", sa.String(length=160), nullable=False, server_default="General"),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("mode", sa.String(length=40), nullable=False, server_default="full_syllabus"),
        sa.Column("difficulty", sa.String(length=20), nullable=False, server_default="mixed"),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("total_marks", sa.Float(), nullable=False, server_default="0"),
        sa.Column("negative_marking_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("negative_mark_penalty", sa.Float(), nullable=False, server_default="0"),
        sa.Column("score_floor_zero", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("config_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mock_exams_user_id", "mock_exams", ["user_id"])
    op.create_index("ix_mock_exams_subject_id", "mock_exams", ["subject_id"])

    op.create_table(
        "mock_exam_sections",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("exam_id", sa.String(length=36), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("question_type", sa.String(length=20), nullable=False),
        sa.Column("marks_per_question", sa.Float(), nullable=False),
        sa.Column("total_marks", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["exam_id"], ["mock_exams.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("exam_id", "order_index", name="uq_mock_section_exam_order"),
    )
    op.create_index("ix_mock_exam_sections_exam_id", "mock_exam_sections", ["exam_id"])

    op.create_table(
        "mock_exam_questions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("exam_id", sa.String(length=36), nullable=False),
        sa.Column("section_id", sa.Integer(), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("question_type", sa.String(length=20), nullable=False),
        sa.Column("canonical_topic", sa.String(length=255), nullable=False),
        sa.Column("unit_name", sa.String(length=200), nullable=True),
        sa.Column("difficulty", sa.String(length=20), nullable=False, server_default="medium"),
        sa.Column("marks", sa.Float(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=True),
        sa.Column("correct_index", sa.Integer(), nullable=True),
        sa.Column("model_answer", sa.Text(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
        sa.Column("rubric_json", sa.JSON(), nullable=True),
        sa.Column("source_reference", sa.JSON(), nullable=True),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("source_question_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["exam_id"], ["mock_exams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["section_id"], ["mock_exam_sections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_question_id"], ["quiz_question_bank.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("exam_id", "order_index", name="uq_mock_question_exam_order"),
    )
    op.create_index("ix_mock_exam_questions_exam_id", "mock_exam_questions", ["exam_id"])
    op.create_index("ix_mock_exam_questions_canonical_topic", "mock_exam_questions", ["canonical_topic"])
    op.create_index("ix_mock_exam_questions_fingerprint", "mock_exam_questions", ["fingerprint"])

    op.create_table(
        "mock_exam_attempts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("exam_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="in_progress"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_saved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result_summary", sa.JSON(), nullable=True),
        sa.Column("mistakes_synced", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(["exam_id"], ["mock_exams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mock_exam_attempts_exam_id", "mock_exam_attempts", ["exam_id"])
    op.create_index("ix_mock_exam_attempts_user_id", "mock_exam_attempts", ["user_id"])
    op.create_index("ix_mock_exam_attempts_status", "mock_exam_attempts", ["status"])

    op.create_table(
        "mock_exam_responses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("attempt_id", sa.String(length=36), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("selected_index", sa.Integer(), nullable=True),
        sa.Column("descriptive_text", sa.Text(), nullable=True),
        sa.Column("marked_for_review", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("revision_seq", sa.Integer(), nullable=False, default=0, server_default="0"),
        sa.Column("active_seconds_est", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column("awarded_marks", sa.Float(), nullable=True),
        sa.Column("negative_deducted", sa.Float(), nullable=False, server_default="0"),
        sa.Column("grading_status", sa.String(length=30), nullable=False, server_default="pending"),
        sa.Column("feedback_json", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["attempt_id"], ["mock_exam_attempts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["question_id"], ["mock_exam_questions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("attempt_id", "question_id", name="uq_mock_response_attempt_question"),
    )
    op.create_index("ix_mock_exam_responses_attempt_id", "mock_exam_responses", ["attempt_id"])


def downgrade():
    op.drop_index("ix_mock_exam_responses_attempt_id", table_name="mock_exam_responses")
    op.drop_table("mock_exam_responses")
    op.drop_index("ix_mock_exam_attempts_status", table_name="mock_exam_attempts")
    op.drop_index("ix_mock_exam_attempts_user_id", table_name="mock_exam_attempts")
    op.drop_index("ix_mock_exam_attempts_exam_id", table_name="mock_exam_attempts")
    op.drop_table("mock_exam_attempts")
    op.drop_index("ix_mock_exam_questions_fingerprint", table_name="mock_exam_questions")
    op.drop_index("ix_mock_exam_questions_canonical_topic", table_name="mock_exam_questions")
    op.drop_index("ix_mock_exam_questions_exam_id", table_name="mock_exam_questions")
    op.drop_table("mock_exam_questions")
    op.drop_index("ix_mock_exam_sections_exam_id", table_name="mock_exam_sections")
    op.drop_table("mock_exam_sections")
    op.drop_index("ix_mock_exams_subject_id", table_name="mock_exams")
    op.drop_index("ix_mock_exams_user_id", table_name="mock_exams")
    op.drop_table("mock_exams")
