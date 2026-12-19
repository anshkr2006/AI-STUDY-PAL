"""Database models for the AI Viva Simulator."""

from datetime import datetime, timezone

from app.extensions import db


class VivaSession(db.Model):
    """Represents an interactive text-based viva examination session."""

    __tablename__ = "viva_sessions"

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
    difficulty = db.Column(db.String(20), nullable=False, default="medium")
    status = db.Column(db.String(20), nullable=False, default="in_progress")
    overall_score = db.Column(db.Float, nullable=True)
    clarity_assessment = db.Column(db.String(40), nullable=True)
    final_summary = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    subject = db.relationship("Subject")
    turns = db.relationship(
        "VivaTurn",
        back_populates="session",
        lazy="select",
        order_by="VivaTurn.turn_number",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict[str, object]:
        """Serialize viva session and all turns."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "topic_name": self.topic_name,
            "difficulty": self.difficulty,
            "status": self.status,
            "overall_score": self.overall_score,
            "clarity_assessment": self.clarity_assessment,
            "final_summary": self.final_summary,
            "evaluation_note": "Scores estimate textual alignment with study materials and cannot establish factual accuracy.",
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "turns": [t.to_dict() for t in self.turns],
        }


class VivaTurn(db.Model):
    """Represents a single question-answer-evaluation turn in a VivaSession."""

    __tablename__ = "viva_turns"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(
        db.Integer,
        db.ForeignKey("viva_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    turn_number = db.Column(db.Integer, nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    reference_answer = db.Column(db.Text, nullable=False)
    source_reference = db.Column(db.JSON, nullable=True)
    student_answer = db.Column(db.Text, nullable=True)
    score = db.Column(db.Float, nullable=True)  # 0 to 10
    clarity_label = db.Column(db.String(40), nullable=True)
    feedback = db.Column(db.Text, nullable=True)
    is_prerequisite_check = db.Column(db.Boolean, nullable=False, default=False)

    session = db.relationship("VivaSession", back_populates="turns")

    def to_dict(self) -> dict[str, object]:
        """Serialize viva turn (exposing reference_answer only after student answers)."""
        answered = self.student_answer is not None
        return {
            "id": self.id,
            "turn_number": self.turn_number,
            "question_text": self.question_text,
            "source_reference": self.source_reference if answered else None,
            "reference_answer": self.reference_answer if answered else None,
            "student_answer": self.student_answer,
            "score": self.score,
            "clarity_label": self.clarity_label,
            "feedback": self.feedback,
            "is_prerequisite_check": self.is_prerequisite_check,
        }
