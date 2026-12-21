"""Database models for Phase 8C — Adaptive Learning Engine."""

from datetime import datetime, timezone
import uuid

from app.extensions import db

ADAPTIVE_STATUSES = ("in_progress", "completed", "abandoned")
ADAPTIVE_DIFFICULTIES = ("easy", "medium", "hard")


class AdaptiveSession(db.Model):
    """Persistent personalized practice session composed from student learning history."""

    __tablename__ = "adaptive_sessions"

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
    focus_topic = db.Column(db.String(255), nullable=True)
    requested_count = db.Column(db.Integer, nullable=False, default=10)
    actual_count = db.Column(db.Integer, nullable=False, default=0)
    selected_difficulty = db.Column(db.String(20), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="in_progress", index=True)
    correct_count = db.Column(db.Integer, nullable=False, default=0)
    answered_count = db.Column(db.Integer, nullable=False, default=0)
    newly_recorded_mistakes = db.Column(db.Integer, nullable=False, default=0)
    score_percent = db.Column(db.Float, nullable=False, default=0.0)
    topic_breakdown = db.Column(db.JSON, nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    subject = db.relationship("Subject")
    items = db.relationship(
        "AdaptiveSessionItem",
        back_populates="session",
        lazy="select",
        order_by="AdaptiveSessionItem.order_index",
        cascade="all, delete-orphan",
    )

    def to_summary_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else "All Subjects",
            "focus_topic": self.focus_topic,
            "requested_count": self.requested_count,
            "actual_count": self.actual_count,
            "selected_difficulty": self.selected_difficulty,
            "status": self.status,
            "correct_count": self.correct_count,
            "answered_count": self.answered_count,
            "newly_recorded_mistakes": self.newly_recorded_mistakes,
            "score_percent": self.score_percent,
            "topic_breakdown": self.topic_breakdown or [],
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }

    def to_detail_dict(self) -> dict[str, object]:
        data = self.to_summary_dict()
        data["items"] = [item.to_dict() for item in self.items]
        return data


class AdaptiveSessionItem(db.Model):
    """Individual question snapshot inside an AdaptiveSession.

    Unanswered items NEVER expose correct_index, correctness flags, or explanations.
    """

    __tablename__ = "adaptive_session_items"
    __table_args__ = (
        db.UniqueConstraint("session_id", "order_index", name="uq_adaptive_item_session_order"),
    )

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(
        db.String(36),
        db.ForeignKey("adaptive_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    order_index = db.Column(db.Integer, nullable=False)
    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subjects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    canonical_topic = db.Column(db.String(255), nullable=False, index=True)
    source_question_id = db.Column(
        db.Integer,
        db.ForeignKey("quiz_question_bank.id", ondelete="SET NULL"),
        nullable=True,
    )
    question_text = db.Column(db.Text, nullable=False)
    options = db.Column(db.JSON, nullable=False)
    correct_index = db.Column(db.Integer, nullable=False)
    explanation = db.Column(db.Text, nullable=False, default="")
    source_reference = db.Column(db.JSON, nullable=True)
    difficulty = db.Column(db.String(20), nullable=False, default="medium")
    selection_reason = db.Column(db.String(255), nullable=False, default="")
    selection_group = db.Column(db.String(40), nullable=False, default="weak_concept")
    is_concept_transfer = db.Column(db.Boolean, nullable=False, default=False)
    is_identical_retry = db.Column(db.Boolean, nullable=False, default=False)
    fingerprint = db.Column(db.String(64), nullable=False, index=True)

    selected_index = db.Column(db.Integer, nullable=True)
    is_correct = db.Column(db.Boolean, nullable=True)
    submitted_at = db.Column(db.DateTime(timezone=True), nullable=True)

    session = db.relationship("AdaptiveSession", back_populates="items")
    subject = db.relationship("Subject")

    def to_dict(self) -> dict[str, object]:
        answered = self.submitted_at is not None
        base: dict[str, object] = {
            "id": self.id,
            "order_index": self.order_index,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "canonical_topic": self.canonical_topic,
            "question_text": self.question_text,
            "options": self.options,
            "difficulty": self.difficulty,
            "selection_reason": self.selection_reason,
            "selection_group": self.selection_group,
            "is_concept_transfer": self.is_concept_transfer,
            "is_identical_retry": self.is_identical_retry,
            "answered": answered,
        }
        if answered:
            src_ref = self.source_reference if isinstance(self.source_reference, dict) else {}
            base.update(
                {
                    "selected_index": self.selected_index,
                    "correct_index": self.correct_index,
                    "correct_answer_text": (
                        str(self.options[self.correct_index])
                        if 0 <= self.correct_index < len(self.options or [])
                        else None
                    ),
                    "is_correct": self.is_correct,
                    "explanation": self.explanation,
                    "source_reference": self.source_reference,
                    "question_origin": src_ref.get("origin") or ("manual_bank" if self.source_question_id else "grounded_pdf"),
                    "practice_classification": src_ref.get("classification") or self.selection_group,
                    "submitted_at": self.submitted_at.isoformat(),
                }
            )
        return base
