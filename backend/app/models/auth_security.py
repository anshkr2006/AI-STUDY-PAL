"""Database models for pending registrations, email OTP challenges, and password resets."""

from datetime import datetime, timezone

from app.extensions import db


class PendingRegistration(db.Model):
    """Stores an unverified registration before OTP confirmation activates a User row."""

    __tablename__ = "pending_registrations"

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
    expires_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    challenges = db.relationship(
        "EmailVerificationChallenge",
        back_populates="pending_registration",
        lazy="select",
        cascade="all, delete-orphan",
    )


class EmailVerificationChallenge(db.Model):
    """Stores keyed-HMAC digests of short numeric email verification OTPs."""

    __tablename__ = "email_verification_challenges"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), nullable=False, index=True)
    pending_registration_id = db.Column(
        db.Integer,
        db.ForeignKey("pending_registrations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    purpose = db.Column(db.String(40), nullable=False, default="signup_otp")
    challenge_nonce = db.Column(db.String(64), nullable=False)
    otp_hmac = db.Column(db.String(128), nullable=False)
    attempt_count = db.Column(db.Integer, nullable=False, default=0)
    max_attempts = db.Column(db.Integer, nullable=False, default=5)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
        default=lambda: datetime.now(timezone.utc),
    )
    expires_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    consumed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    invalidated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)

    pending_registration = db.relationship(
        "PendingRegistration",
        back_populates="challenges",
    )


class PasswordResetToken(db.Model):
    """Stores SHA-256 digests of single-use password reset tokens."""

    __tablename__ = "password_reset_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    purpose = db.Column(db.String(40), nullable=False, default="password_reset")
    token_digest = db.Column(db.String(128), unique=True, index=True, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
        default=lambda: datetime.now(timezone.utc),
    )
    expires_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    consumed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    invalidated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    requested_ip = db.Column(db.String(64), nullable=True)


class ExternalAuthIdentity(db.Model):
    """Links a User account to a verified external identity provider subject."""

    __tablename__ = "external_auth_identities"
    __table_args__ = (
        db.UniqueConstraint(
            "provider",
            "provider_subject",
            name="uq_external_auth_provider_sub",
        ),
        db.UniqueConstraint(
            "user_id",
            "provider",
            name="uq_external_auth_user_provider",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider = db.Column(db.String(32), nullable=False, default="google")
    provider_subject = db.Column(db.String(255), nullable=False)
    provider_email = db.Column(db.String(255), nullable=True)
    email_verified = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)

    user = db.relationship("User", back_populates="external_identities")


class AuthSession(db.Model):
    """Server-backed active login session for device visibility and revocation."""

    __tablename__ = "auth_sessions"

    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(64), unique=True, index=True, nullable=False)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    credential_digest = db.Column(db.String(128), nullable=False)
    browser_name = db.Column(db.String(64), nullable=False, default="Unknown browser")
    os_name = db.Column(db.String(64), nullable=False, default="Unknown OS")
    device_category = db.Column(db.String(24), nullable=False, default="desktop")
    auth_method = db.Column(db.String(32), nullable=False, default="password")
    is_remembered = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
        default=lambda: datetime.now(timezone.utc),
    )
    last_activity_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
        default=lambda: datetime.now(timezone.utc),
    )
    expires_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    revoked_at = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    revocation_reason = db.Column(db.String(64), nullable=True)


class EmailDailyBudget(db.Model):
    """Persistent UTC-day email budget counter protecting external provider daily limits."""

    __tablename__ = "email_daily_budgets"

    id = db.Column(db.Integer, primary_key=True)
    budget_date = db.Column(db.Date, nullable=False, unique=True, index=True)
    total_sent = db.Column(db.Integer, nullable=False, default=0)
    signup_sent = db.Column(db.Integer, nullable=False, default=0)
    security_sent = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
