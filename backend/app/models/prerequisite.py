"""Database model for concept prerequisite relationships."""

from datetime import datetime, timezone

from app.extensions import db


class TopicPrerequisite(db.Model):
    """Represents a directed prerequisite edge: prerequisite_topic -> topic_name."""

    __tablename__ = "topic_prerequisites"
    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "subject_id",
            "topic_name",
            "prerequisite_topic",
            name="uq_user_subject_prereq",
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
    topic_name = db.Column(db.String(255), nullable=False)
    prerequisite_topic = db.Column(db.String(255), nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict[str, object]:
        """Serialize prerequisite edge."""
        return {
            "id": self.id,
            "subject_id": self.subject_id,
            "topic_name": self.topic_name,
            "prerequisite_topic": self.prerequisite_topic,
        }
