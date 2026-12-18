"""Database models for the Intelligent Quiz System."""

from datetime import datetime, timezone

from app.extensions import db

DIFFICULTY_LEVELS = ("easy", "medium", "hard")


class QuizQuestionBank(db.Model):
    """Stores manual or source-grounded MCQ questions per user, subject, and topic."""

    __tablename__ = "quiz_question_bank"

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
    topic_name = db.Column(db.String(255), nullable=False, index=True)
    difficulty = db.Column(db.String(20), nullable=False, default="medium")
    question_text = db.Column(db.Text, nullable=False)
    options = db.Column(db.JSON, nullable=False)  # list of 4 strings
    correct_index = db.Column(db.Integer, nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    source_reference = db.Column(db.JSON, nullable=True)  # {document_title, page_number}
    is_ai_generated = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def to_public_dict(self) -> dict[str, object]:
        """Serialize question WITHOUT exposing correct_index or explanation."""
        return {
            "id": self.id,
            "subject_id": self.subject_id,
            "topic_name": self.topic_name,
            "difficulty": self.difficulty,
            "question_text": self.question_text,
            "options": self.options,
            "is_ai_generated": self.is_ai_generated,
        }

    def to_review_dict(self) -> dict[str, object]:
        """Serialize full question including answer and explanation for post-submit review."""
        return {
            **self.to_public_dict(),
            "correct_index": self.correct_index,
            "explanation": self.explanation,
            "source_reference": self.source_reference,
        }


class QuizAttempt(db.Model):
    """Stores a student's quiz session, score, and timing."""

    __tablename__ = "quiz_attempts"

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
    time_limit_seconds = db.Column(db.Integer, nullable=False, default=300)
    duration_seconds = db.Column(db.Integer, nullable=True)
    total_questions = db.Column(db.Integer, nullable=False, default=0)
    correct_count = db.Column(db.Integer, nullable=False, default=0)
    score_percent = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(20), nullable=False, default="in_progress")
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    submitted_at = db.Column(db.DateTime(timezone=True), nullable=True)

    subject = db.relationship("Subject")
    responses = db.relationship(
        "QuizResponse",
        back_populates="attempt",
        lazy="select",
        order_by="QuizResponse.id",
        cascade="all, delete-orphan",
    )

    def to_dict(self, include_answers: bool = False) -> dict[str, object]:
        """Serialize attempt; only include answers/explanations after submission."""
        show_solutions = include_answers and self.status == "submitted"
        return {
            "id": self.id,
            "user_id": self.user_id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "topic_name": self.topic_name,
            "difficulty": self.difficulty,
            "time_limit_seconds": self.time_limit_seconds,
            "duration_seconds": self.duration_seconds,
            "total_questions": self.total_questions,
            "correct_count": self.correct_count,
            "score_percent": self.score_percent,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
            "items": [r.to_dict(include_solution=show_solutions) for r in self.responses],
        }


class QuizResponse(db.Model):
    """Stores a single question-and-answer entry within a QuizAttempt."""

    __tablename__ = "quiz_responses"

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(
        db.Integer,
        db.ForeignKey("quiz_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id = db.Column(
        db.Integer,
        db.ForeignKey("quiz_question_bank.id", ondelete="CASCADE"),
        nullable=False,
    )
    selected_index = db.Column(db.Integer, nullable=True)
    is_correct = db.Column(db.Boolean, nullable=True)

    attempt = db.relationship("QuizAttempt", back_populates="responses")
    question = db.relationship("QuizQuestionBank")

    def to_dict(self, include_solution: bool = False) -> dict[str, object]:
        """Serialize response and associated question (hiding solution until submitted)."""
        q_dict = (
            self.question.to_review_dict()
            if include_solution
            else self.question.to_public_dict()
        )
        return {
            "response_id": self.id,
            "question_id": self.question_id,
            "selected_index": self.selected_index,
            "is_correct": self.is_correct if include_solution else None,
            "question": q_dict,
        }
