"""SQLAlchemy models for persistent AI Academic Mentor conversations and usage."""

from datetime import datetime, timezone

from app.extensions import db


class MentorConversation(db.Model):
    """A persistent AI Mentor chat thread scoped to one student (and optional subject)."""

    __tablename__ = "mentor_conversations"

    id = db.Column(db.Integer, primary_key=True)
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
    title = db.Column(db.String(200), nullable=False, default="New conversation")
    language_preference = db.Column(db.String(20), nullable=False, default="auto")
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
        index=True,
    )

    messages = db.relationship(
        "MentorMessage",
        backref="conversation",
        cascade="all, delete-orphan",
        lazy=True,
        order_by="MentorMessage.created_at.asc(), MentorMessage.id.asc()",
    )
    subject = db.relationship("Subject", lazy=True)

    def to_dict(self, include_messages: bool = False) -> dict:
        data = {
            "id": self.id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "subject_code": self.subject.subject_code if self.subject else None,
            "title": self.title,
            "language_preference": self.language_preference,
            "message_count": len(self.messages),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_messages:
            data["messages"] = [m.to_dict() for m in self.messages]
        return data


class MentorMessage(db.Model):
    """A single user or assistant turn within a MentorConversation."""

    __tablename__ = "mentor_messages"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(
        db.Integer,
        db.ForeignKey("mentor_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = db.Column(db.String(20), nullable=False)  # 'user' | 'assistant'
    content = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="completed")  # completed|failed|stopped|streaming
    provider_used = db.Column(db.String(40), nullable=True)  # gemini|local_extractive|user
    model_name = db.Column(db.String(80), nullable=True)
    ai_generated = db.Column(db.Boolean, nullable=False, default=False)
    citations_json = db.Column(db.JSON, nullable=True)
    context_disclosure_json = db.Column(db.JSON, nullable=True)
    error_code = db.Column(db.String(40), nullable=True)
    error_message = db.Column(db.String(300), nullable=True)
    input_tokens_est = db.Column(db.Integer, nullable=False, default=0)
    output_tokens_est = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "conversation_id": self.conversation_id,
            "role": self.role,
            "content": self.content,
            "status": self.status,
            "provider_used": self.provider_used,
            "model_name": self.model_name,
            "ai_generated": self.ai_generated,
            "citations": self.citations_json or [],
            "context_disclosure": self.context_disclosure_json,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "input_tokens_est": self.input_tokens_est,
            "output_tokens_est": self.output_tokens_est,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class MentorUsage(db.Model):
    """Daily AI Mentor usage counters for per-user and project-wide budgets."""

    __tablename__ = "mentor_usage"
    __table_args__ = (
        db.UniqueConstraint("scope", "user_id", "usage_date", name="uq_mentor_usage_scope_user_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    scope = db.Column(db.String(16), nullable=False, index=True)  # 'user' | 'global'
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    usage_date = db.Column(db.Date, nullable=False, index=True)
    request_count = db.Column(db.Integer, nullable=False, default=0)
    input_tokens_est = db.Column(db.Integer, nullable=False, default=0)
    output_tokens_est = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
