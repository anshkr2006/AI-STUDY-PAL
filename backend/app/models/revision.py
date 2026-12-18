"""Database models for Smart Revision System (SM-2 Spaced Repetition)."""

from datetime import date, datetime, timezone

from app.extensions import db


class RevisionCard(db.Model):
    """Represents a flashcard / recall prompt scheduled via SM-2 spaced repetition."""

    __tablename__ = "revision_cards"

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
    topic_name = db.Column(db.String(255), nullable=False)
    front_prompt = db.Column(db.Text, nullable=False)
    back_answer = db.Column(db.Text, nullable=False)
    source_reference = db.Column(db.JSON, nullable=True)

    # SM-2 state
    repetitions = db.Column(db.Integer, nullable=False, default=0)
    interval_days = db.Column(db.Integer, nullable=False, default=0)
    ease_factor = db.Column(db.Float, nullable=False, default=2.5)
    next_review_date = db.Column(
        db.Date,
        nullable=False,
        default=lambda: datetime.now(timezone.utc).date(),
        index=True,
    )
    last_reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    subject = db.relationship("Subject")
    logs = db.relationship(
        "RevisionLog",
        back_populates="card",
        lazy="select",
        order_by="RevisionLog.reviewed_at.desc()",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict[str, object]:
        """Serialize flashcard and SM-2 schedule metadata."""
        today = datetime.now(timezone.utc).date()
        return {
            "id": self.id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "topic_name": self.topic_name,
            "front_prompt": self.front_prompt,
            "back_answer": self.back_answer,
            "source_reference": self.source_reference,
            "repetitions": self.repetitions,
            "interval_days": self.interval_days,
            "ease_factor": round(self.ease_factor, 2),
            "next_review_date": self.next_review_date.isoformat(),
            "is_due_today": self.next_review_date <= today,
            "last_reviewed_at": (
                self.last_reviewed_at.isoformat() if self.last_reviewed_at else None
            ),
        }


class RevisionLog(db.Model):
    """Stores historical recall review events for a RevisionCard."""

    __tablename__ = "revision_logs"

    id = db.Column(db.Integer, primary_key=True)
    card_id = db.Column(
        db.Integer,
        db.ForeignKey("revision_cards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    quality = db.Column(db.Integer, nullable=False)  # 0 to 5
    new_interval_days = db.Column(db.Integer, nullable=False)
    reviewed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    card = db.relationship("RevisionCard", back_populates="logs")

    def to_dict(self) -> dict[str, object]:
        """Serialize revision log entry."""
        return {
            "id": self.id,
            "card_id": self.card_id,
            "topic_name": self.card.topic_name if self.card else None,
            "quality": self.quality,
            "new_interval_days": self.new_interval_days,
            "reviewed_at": self.reviewed_at.isoformat(),
        }
