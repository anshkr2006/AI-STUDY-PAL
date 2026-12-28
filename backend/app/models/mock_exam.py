"""Database models for Phase 8E — Intelligent Mock Exam Simulator."""

from __future__ import annotations

from datetime import datetime, timezone
import uuid

from app.extensions import db

MOCK_EXAM_MODES = (
    "full_syllabus",
    "university_pattern",
    "weakness_based",
    "survival_mock",
    "custom",
)
MOCK_QUESTION_TYPES = ("mcq", "short", "long")
MOCK_ATTEMPT_STATUSES = ("in_progress", "submitted", "expired", "abandoned")
MOCK_GRADING_STATUSES = (
    "pending",
    "graded_objective",
    "estimated_offline",
    "insufficient_evidence",
    "unattempted",
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


class MockExam(db.Model):
    """Stores an immutable mock examination blueprint & configuration."""

    __tablename__ = "mock_exams"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subjects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    subject_name_snapshot = db.Column(db.String(160), nullable=False, default="General")
    title = db.Column(db.String(200), nullable=False)
    mode = db.Column(db.String(40), nullable=False, default="full_syllabus")
    difficulty = db.Column(db.String(20), nullable=False, default="mixed")
    duration_minutes = db.Column(db.Integer, nullable=False, default=60)
    total_marks = db.Column(db.Float, nullable=False, default=0.0)
    negative_marking_enabled = db.Column(db.Boolean, nullable=False, default=False)
    negative_mark_penalty = db.Column(db.Float, nullable=False, default=0.0)
    score_floor_zero = db.Column(db.Boolean, nullable=False, default=True)
    config_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)

    subject = db.relationship("Subject")
    sections = db.relationship(
        "MockExamSection",
        back_populates="exam",
        lazy="select",
        order_by="MockExamSection.order_index",
        cascade="all, delete-orphan",
    )
    questions = db.relationship(
        "MockExamQuestion",
        back_populates="exam",
        lazy="select",
        order_by="MockExamQuestion.order_index",
        cascade="all, delete-orphan",
    )
    attempts = db.relationship(
        "MockExamAttempt",
        back_populates="exam",
        lazy="select",
        order_by="MockExamAttempt.started_at.desc()",
        cascade="all, delete-orphan",
    )

    def to_summary_dict(self) -> dict[str, object]:
        latest_attempt = self.attempts[0] if self.attempts else None
        return {
            "id": self.id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else self.subject_name_snapshot,
            "title": self.title,
            "mode": self.mode,
            "difficulty": self.difficulty,
            "duration_minutes": self.duration_minutes,
            "total_marks": round(float(self.total_marks or 0.0), 2),
            "question_count": len(self.questions),
            "negative_marking_enabled": self.negative_marking_enabled,
            "negative_mark_penalty": round(float(self.negative_mark_penalty or 0.0), 2),
            "score_floor_zero": self.score_floor_zero,
            "config": self.config_json or {},
            "sections": [s.to_dict() for s in self.sections],
            "latest_attempt": latest_attempt.to_summary_dict() if latest_attempt else None,
            "created_at": _iso_utc(self.created_at),
        }


class MockExamSection(db.Model):
    """Logical section inside a MockExam (e.g., Section A — MCQs, Section B — Short Answer)."""

    __tablename__ = "mock_exam_sections"
    __table_args__ = (
        db.UniqueConstraint("exam_id", "order_index", name="uq_mock_section_exam_order"),
    )

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(
        db.String(36),
        db.ForeignKey("mock_exams.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    order_index = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    question_type = db.Column(db.String(20), nullable=False)
    marks_per_question = db.Column(db.Float, nullable=False)
    total_marks = db.Column(db.Float, nullable=False)

    exam = db.relationship("MockExam", back_populates="sections")

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "order_index": self.order_index,
            "name": self.name,
            "question_type": self.question_type,
            "marks_per_question": round(float(self.marks_per_question), 2),
            "total_marks": round(float(self.total_marks), 2),
        }


class MockExamQuestion(db.Model):
    """Immutable question & grading snapshot inside a MockExam."""

    __tablename__ = "mock_exam_questions"
    __table_args__ = (
        db.UniqueConstraint("exam_id", "order_index", name="uq_mock_question_exam_order"),
    )

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(
        db.String(36),
        db.ForeignKey("mock_exams.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_id = db.Column(
        db.Integer,
        db.ForeignKey("mock_exam_sections.id", ondelete="CASCADE"),
        nullable=False,
    )
    order_index = db.Column(db.Integer, nullable=False)
    question_type = db.Column(db.String(20), nullable=False)
    canonical_topic = db.Column(db.String(255), nullable=False, index=True)
    unit_name = db.Column(db.String(200), nullable=True)
    difficulty = db.Column(db.String(20), nullable=False, default="medium")
    marks = db.Column(db.Float, nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    options = db.Column(db.JSON, nullable=True)
    correct_index = db.Column(db.Integer, nullable=True)
    model_answer = db.Column(db.Text, nullable=True)
    explanation = db.Column(db.Text, nullable=False, default="")
    rubric_json = db.Column(db.JSON, nullable=True)
    source_reference = db.Column(db.JSON, nullable=True)
    fingerprint = db.Column(db.String(64), nullable=False, index=True)
    source_question_id = db.Column(
        db.Integer,
        db.ForeignKey("quiz_question_bank.id", ondelete="SET NULL"),
        nullable=True,
    )

    exam = db.relationship("MockExam", back_populates="questions")
    section = db.relationship("MockExamSection")

    def to_active_dict(self) -> dict[str, object]:
        """Strict privacy-safe serializer during active exams.

        NEVER exposes correct_index, model_answer, explanation, rubric_json,
        or source excerpts/details that reveal answers.
        """
        rubric = self.rubric_json if isinstance(self.rubric_json, dict) else {}
        return {
            "id": self.id,
            "section_id": self.section_id,
            "section_name": self.section.name if self.section else "",
            "order_index": self.order_index,
            "question_type": self.question_type,
            "canonical_topic": self.canonical_topic,
            "unit_name": self.unit_name,
            "difficulty": self.difficulty,
            "marks": round(float(self.marks), 2),
            "question_text": self.question_text,
            "options": self.options if self.question_type == "mcq" else None,
            "or_group_id": rubric.get("or_group_id"),
            "or_label": rubric.get("or_label"),
        }

    def to_review_dict(self) -> dict[str, object]:
        """Full post-submission review serializer including answer & source provenance."""
        data = self.to_active_dict()
        data.update(
            {
                "correct_index": self.correct_index,
                "model_answer": self.model_answer,
                "explanation": self.explanation,
                "source_reference": self.source_reference,
                "rubric": self.rubric_json,
            }
        )
        return data


class MockExamAttempt(db.Model):
    """Server-authoritative timed attempt of a MockExam."""

    __tablename__ = "mock_exam_attempts"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    exam_id = db.Column(
        db.String(36),
        db.ForeignKey("mock_exams.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status = db.Column(db.String(20), nullable=False, default="in_progress", index=True)
    started_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    last_saved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    submitted_at = db.Column(db.DateTime(timezone=True), nullable=True)
    result_summary = db.Column(db.JSON, nullable=True)
    mistakes_synced = db.Column(db.Boolean, nullable=False, default=False)

    exam = db.relationship("MockExam", back_populates="attempts")
    responses = db.relationship(
        "MockExamResponse",
        back_populates="attempt",
        lazy="select",
        cascade="all, delete-orphan",
    )

    def to_summary_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "exam_id": self.exam_id,
            "status": self.status,
            "started_at": _iso_utc(self.started_at),
            "expires_at": _iso_utc(self.expires_at),
            "last_saved_at": _iso_utc(self.last_saved_at),
            "submitted_at": _iso_utc(self.submitted_at),
            "server_time": _iso_utc(_utc_now()),
            "result_summary": self.result_summary,
        }


class MockExamResponse(db.Model):
    """Per-question autosaved response and post-submission grading."""

    __tablename__ = "mock_exam_responses"
    __table_args__ = (
        db.UniqueConstraint("attempt_id", "question_id", name="uq_mock_response_attempt_question"),
    )

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(
        db.String(36),
        db.ForeignKey("mock_exam_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id = db.Column(
        db.Integer,
        db.ForeignKey("mock_exam_questions.id", ondelete="CASCADE"),
        nullable=False,
    )
    selected_index = db.Column(db.Integer, nullable=True)
    descriptive_text = db.Column(db.Text, nullable=True)
    marked_for_review = db.Column(db.Boolean, nullable=False, default=False)
    revision_seq = db.Column(db.Integer, nullable=False, default=0)
    active_seconds_est = db.Column(db.Integer, nullable=False, default=0)
    saved_at = db.Column(db.DateTime(timezone=True), nullable=True)

    is_correct = db.Column(db.Boolean, nullable=True)
    awarded_marks = db.Column(db.Float, nullable=True)
    negative_deducted = db.Column(db.Float, nullable=False, default=0.0)
    grading_status = db.Column(db.String(30), nullable=False, default="pending")
    feedback_json = db.Column(db.JSON, nullable=True)

    attempt = db.relationship("MockExamAttempt", back_populates="responses")
    question = db.relationship("MockExamQuestion")

    def to_active_dict(self) -> dict[str, object]:
        return {
            "question_id": self.question_id,
            "selected_index": self.selected_index,
            "descriptive_text": self.descriptive_text or "",
            "marked_for_review": self.marked_for_review,
            "revision_seq": self.revision_seq,
            "active_seconds_est": self.active_seconds_est,
            "saved_at": _iso_utc(self.saved_at),
            "or_selected": self.grading_status == "or_selected",
            "or_standby": self.grading_status == "or_standby",
        }

    def to_review_dict(self) -> dict[str, object]:
        data = self.to_active_dict()
        data.update(
            {
                "is_correct": self.is_correct,
                "awarded_marks": round(float(self.awarded_marks), 2) if self.awarded_marks is not None else None,
                "negative_deducted": round(float(self.negative_deducted or 0.0), 2),
                "grading_status": self.grading_status,
                "feedback": self.feedback_json,
            }
        )
        return data
