"""User database model with email normalization and Werkzeug password hashing."""

from datetime import datetime, timezone
from flask_login import UserMixin
from sqlalchemy.orm import validates
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


class User(UserMixin, db.Model):
    """Represents a registered application user."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, index=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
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
    default_daily_hours = db.Column(db.Float, nullable=False, default=3.0)
    default_quiz_difficulty = db.Column(db.String(20), nullable=False, default="medium")
    external_ai_consent = db.Column(db.Boolean, nullable=False, default=False)

    subjects = db.relationship(
        "Subject",
        back_populates="user",
        lazy="select",
        cascade="all, delete-orphan",
    )

    def __init__(self, name: str, email: str, password: str | None = None) -> None:
        """Initialize a User instance and optionally hash an initial password."""
        self.name = name.strip() if isinstance(name, str) else name
        self.email = email
        if password is not None:
            self.set_password(password)

    @staticmethod
    def normalize_email(email: str) -> str:
        """Strip surrounding whitespace and lowercase an email address."""
        if not isinstance(email, str) or not email.strip():
            raise ValueError("Email must be a non-empty string.")
        return email.strip().lower()

    @validates("email")
    def _validate_email(self, _key: str, address: str) -> str:
        """Normalize email addresses automatically before persistence."""
        return self.normalize_email(address)

    def set_password(self, password: str) -> None:
        """Hash and store a password using Werkzeug's secure password hasher."""
        if not isinstance(password, str) or not password:
            raise ValueError("Password must be a non-empty string.")
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verify a plain-text password against the stored password hash."""
        if not password or not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        """Return a safe string representation without sensitive fields."""
        return f"<User id={self.id} email={self.email!r}>"
