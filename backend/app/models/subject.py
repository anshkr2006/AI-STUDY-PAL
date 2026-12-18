"""Subject database model for organizing student courses."""

from datetime import datetime, timezone

from app.extensions import db


class Subject(db.Model):
    """Represents a course/subject owned by a specific user."""

    __tablename__ = "subjects"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = db.Column(db.String(150), nullable=False)
    subject_code = db.Column(db.String(40), nullable=True)
    semester = db.Column(db.String(50), nullable=True)
    description = db.Column(db.Text, nullable=True)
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

    user = db.relationship("User", back_populates="subjects")
    documents = db.relationship(
        "StudyDocument",
        back_populates="subject",
        lazy="select",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict[str, object]:
        """Serialize subject fields into a JSON-safe dictionary."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.name,
            "subject_code": self.subject_code,
            "semester": self.semester,
            "description": self.description,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    def __repr__(self) -> str:
        """Return a concise string representation."""
        return f"<Subject id={self.id} user_id={self.user_id} name={self.name!r}>"
