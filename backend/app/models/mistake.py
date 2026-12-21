"""Database models for the Intelligent Mistake Notebook (Phase 8B)."""

from datetime import datetime, timezone
import uuid

from app.extensions import db

MISTAKE_STATUSES = ("unresolved", "improving", "resolved")
OCCURRENCE_TYPES = (
    "quiz_incorrect",
    "quiz_skipped",
    "retry_correct",
    "retry_incorrect",
    "reopened",
    "historical_backfill",
)


class MistakeRecord(db.Model):
    """Represents a unique question a student got wrong or skipped within a subject."""

    __tablename__ = "mistake_records"
    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "subject_id",
            "fingerprint",
            name="uq_mistake_user_subject_fp",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subjects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    canonical_topic = db.Column(db.String(255), nullable=False, index=True)
    fingerprint = db.Column(db.String(64), nullable=False, index=True)

    original_question_id = db.Column(
        db.Integer,
        db.ForeignKey("quiz_question_bank.id", ondelete="SET NULL"),
        nullable=True,
    )
    question_text = db.Column(db.Text, nullable=False)
    options = db.Column(db.JSON, nullable=False)  # list of 4 option strings
    correct_index = db.Column(db.Integer, nullable=False)
    correct_answer_text = db.Column(db.Text, nullable=False)
    explanation = db.Column(db.Text, nullable=False, default="")
    source_reference = db.Column(db.JSON, nullable=True)  # {document_title, page_number}

    last_selected_index = db.Column(db.Integer, nullable=True)
    last_selected_text = db.Column(db.Text, nullable=True)

    mistake_count = db.Column(db.Integer, nullable=False, default=1)
    retry_count = db.Column(db.Integer, nullable=False, default=0)
    successful_retry_count = db.Column(db.Integer, nullable=False, default=0)
    consecutive_correct_retries = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="unresolved", index=True)

    linked_revision_card_id = db.Column(
        db.Integer,
        db.ForeignKey("revision_cards.id", ondelete="SET NULL"),
        nullable=True,
    )

    first_incorrect_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    last_incorrect_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    last_reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    subject = db.relationship("Subject")
    occurrences = db.relationship(
        "MistakeOccurrence",
        back_populates="mistake",
        lazy="select",
        order_by="MistakeOccurrence.created_at.desc(), MistakeOccurrence.id.desc()",
        cascade="all, delete-orphan",
    )
    retry_sessions = db.relationship(
        "MistakeRetrySession",
        back_populates="mistake",
        lazy="select",
        cascade="all, delete-orphan",
    )

    def to_dict(self, include_occurrences: bool = False) -> dict[str, object]:
        data: dict[str, object] = {
            "id": self.id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "canonical_topic": self.canonical_topic,
            "fingerprint": self.fingerprint,
            "original_question_id": self.original_question_id,
            "question_text": self.question_text,
            "options": self.options,
            "correct_index": self.correct_index,
            "correct_answer_text": self.correct_answer_text,
            "explanation": self.explanation,
            "source_reference": self.source_reference,
            "last_selected_index": self.last_selected_index,
            "last_selected_text": self.last_selected_text,
            "mistake_count": self.mistake_count,
            "is_repeated": self.mistake_count >= 2,
            "retry_count": self.retry_count,
            "successful_retry_count": self.successful_retry_count,
            "consecutive_correct_retries": self.consecutive_correct_retries,
            "status": self.status,
            "linked_revision_card_id": self.linked_revision_card_id,
            "first_incorrect_at": self.first_incorrect_at.isoformat(),
            "last_incorrect_at": self.last_incorrect_at.isoformat(),
            "last_reviewed_at": self.last_reviewed_at.isoformat() if self.last_reviewed_at else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
        if include_occurrences:
            data["occurrences"] = [o.to_dict() for o in self.occurrences]
        return data


class MistakeOccurrence(db.Model):
    """Individual historical event for a mistake (quiz wrong, skipped, retry, or reopen)."""

    __tablename__ = "mistake_occurrences"
    __table_args__ = (
        db.UniqueConstraint(
            "mistake_id",
            "quiz_attempt_id",
            "occurrence_type",
            name="uq_mistake_occ_attempt_type",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    mistake_id = db.Column(
        db.Integer,
        db.ForeignKey("mistake_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    quiz_attempt_id = db.Column(
        db.Integer,
        db.ForeignKey("quiz_attempts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    quiz_question_id = db.Column(
        db.Integer,
        db.ForeignKey("quiz_question_bank.id", ondelete="SET NULL"),
        nullable=True,
    )
    retry_session_id = db.Column(db.String(36), nullable=True, index=True)
    selected_index = db.Column(db.Integer, nullable=True)
    selected_text = db.Column(db.Text, nullable=True)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    occurrence_type = db.Column(db.String(30), nullable=False, index=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    mistake = db.relationship("MistakeRecord", back_populates="occurrences")

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "mistake_id": self.mistake_id,
            "quiz_attempt_id": self.quiz_attempt_id,
            "quiz_question_id": self.quiz_question_id,
            "retry_session_id": self.retry_session_id,
            "selected_index": self.selected_index,
            "selected_text": self.selected_text,
            "is_correct": self.is_correct,
            "occurrence_type": self.occurrence_type,
            "created_at": self.created_at.isoformat(),
        }


class MistakeRetrySession(db.Model):
    """Server-controlled retry session preventing answer leakage and duplicate credit."""

    __tablename__ = "mistake_retry_sessions"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    mistake_id = db.Column(
        db.Integer,
        db.ForeignKey("mistake_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # List of {"slot": int, "original_index": int, "text": str}
    shuffled_options = db.Column(db.JSON, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="active")
    selected_slot = db.Column(db.Integer, nullable=True)
    is_correct = db.Column(db.Boolean, nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    submitted_at = db.Column(db.DateTime(timezone=True), nullable=True)

    mistake = db.relationship("MistakeRecord", back_populates="retry_sessions")

    def to_public_dict(self) -> dict[str, object]:
        """Active retry payload: NEVER exposes correct_index, original_index, or explanation."""
        return {
            "session_id": self.id,
            "mistake_id": self.mistake_id,
            "subject_id": self.mistake.subject_id if self.mistake else None,
            "subject_name": self.mistake.subject.name if self.mistake and self.mistake.subject else None,
            "canonical_topic": self.mistake.canonical_topic if self.mistake else None,
            "question_text": self.mistake.question_text if self.mistake else None,
            "options": [opt["text"] for opt in self.shuffled_options],
            "status": self.status,
            "created_at": self.created_at.isoformat(),
        }
