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
    password_hash = db.Column(db.String(255), nullable=True)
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
    email_verified = db.Column(db.Boolean, nullable=False, default=False)
    email_verified_at = db.Column(db.DateTime(timezone=True), nullable=True)
    verification_required = db.Column(db.Boolean, nullable=False, default=False)
    session_version = db.Column(db.Integer, nullable=False, default=1)
    avatar_filename = db.Column(db.String(255), nullable=True)
    avatar_updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    is_guest = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false(), index=True)
    guest_expires_at = db.Column(db.DateTime(timezone=True), nullable=True, index=True)

    subjects = db.relationship(
        "Subject",
        back_populates="user",
        lazy="select",
        cascade="all, delete-orphan",
    )
    external_identities = db.relationship(
        "ExternalAuthIdentity",
        back_populates="user",
        lazy="select",
        cascade="all, delete-orphan",
    )

    def __init__(
        self,
        name: str,
        email: str,
        password: str | None = None,
        *,
        email_verified: bool = False,
        email_verified_at: datetime | None = None,
        verification_required: bool = False,
        session_version: int = 1,
        is_guest: bool = False,
        guest_expires_at: datetime | None = None,
    ) -> None:
        """Initialize a User instance and optionally hash an initial password."""
        self.name = name.strip() if isinstance(name, str) else name
        self.email = email
        self.email_verified = email_verified
        self.email_verified_at = email_verified_at
        self.verification_required = verification_required
        self.session_version = session_version
        self.is_guest = is_guest
        self.guest_expires_at = guest_expires_at
        if password is not None:
            self.set_password(password)

    def get_id(self) -> str:
        """Bind session and remember-me cookies to session_version and active AuthSession."""
        from flask import g, has_request_context

        version = self.session_version if self.session_version is not None else 1
        if has_request_context():
            auth_sid = getattr(g, "current_auth_session_id", None)
            auth_secret = getattr(g, "current_auth_session_secret", None)
            if auth_sid and auth_secret:
                return f"{self.id}:{version}:{auth_sid}:{auth_secret}"
        return f"{self.id}:{version}"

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
