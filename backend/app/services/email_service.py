"""Shared email transport service supporting local Mailpit, SMTP, and isolated test outbox."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import parseaddr
import json
import logging
import smtplib
import threading
from typing import Protocol
from urllib import error as urllib_error
from urllib import request as urllib_request

from flask import current_app
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger(__name__)


class EmailDeliveryError(RuntimeError):
    """Raised when an email cannot be delivered cleanly."""


class EmailBudgetExhaustedError(EmailDeliveryError):
    """Raised when the persistent daily email budget is exhausted."""


@dataclass(frozen=True)
class SentEmail:
    """Immutable record of a dispatched email for isolated test inspection."""

    to: str
    sender: str
    subject: str
    text_body: str
    html_body: str
    sent_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class EmailTransport(Protocol):
    """Transport interface for sending multipart emails."""

    def send(
        self,
        *,
        to: str,
        sender: str,
        subject: str,
        text_body: str,
        html_body: str,
    ) -> None:
        """Deliver a single email message."""


class MemoryEmailTransport:
    """Thread-safe in-memory email transport for isolated unit and E2E tests."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._messages: list[SentEmail] = []

    def send(
        self,
        *,
        to: str,
        sender: str,
        subject: str,
        text_body: str,
        html_body: str,
    ) -> None:
        with self._lock:
            self._messages.append(
                SentEmail(
                    to=to,
                    sender=sender,
                    subject=subject,
                    text_body=text_body,
                    html_body=html_body,
                )
            )

    def get_messages(self, recipient: str | None = None) -> list[SentEmail]:
        """Return captured emails, optionally filtered by normalized recipient."""
        target = recipient.strip().lower() if recipient else None
        with self._lock:
            if not target:
                return list(self._messages)
            return [m for m in self._messages if m.to.strip().lower() == target]

    def clear(self) -> None:
        """Clear all captured emails."""
        with self._lock:
            self._messages.clear()


class SmtpEmailTransport:
    """Standard-library SMTP transport compatible with Mailpit and production SMTP."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        username: str = "",
        password: str = "",
        use_tls: bool = False,
        use_ssl: bool = False,
        timeout: int = 10,
    ) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.use_tls = use_tls
        self.use_ssl = use_ssl
        self.timeout = timeout

    def send(
        self,
        *,
        to: str,
        sender: str,
        subject: str,
        text_body: str,
        html_body: str,
    ) -> None:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = sender
        msg["To"] = to
        msg.set_content(text_body)
        msg.add_alternative(html_body, subtype="html")

        try:
            if self.use_ssl:
                with smtplib.SMTP_SSL(self.host, self.port, timeout=self.timeout) as server:
                    if self.username and self.password:
                        server.login(self.username, self.password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as server:
                    if self.use_tls:
                        server.starttls()
                    if self.username and self.password:
                        server.login(self.username, self.password)
                    server.send_message(msg)
        except (OSError, smtplib.SMTPException) as exc:
            logger.warning("SMTP email delivery failed (host=%s port=%s)", self.host, self.port)
            raise EmailDeliveryError("Unable to send email right now.") from exc


class BrevoHttpEmailTransport:
    """Brevo v3 Transactional Email HTTPS API transport (port 443, zero extra deps)."""

    def __init__(
        self,
        *,
        api_key: str,
        api_url: str = "https://api.brevo.com/v3/smtp/email",
        timeout: int = 10,
    ) -> None:
        self.api_key = api_key
        self.api_url = api_url
        self.timeout = timeout

    def send(
        self,
        *,
        to: str,
        sender: str,
        subject: str,
        text_body: str,
        html_body: str,
    ) -> None:
        if not self.api_key:
            raise EmailDeliveryError("Brevo API key is not configured.")

        sender_name, sender_email = parseaddr(sender)
        if not sender_email:
            sender_email = sender.strip()
        sender_obj: dict[str, str] = {"email": sender_email}
        if sender_name:
            sender_obj["name"] = sender_name

        payload = json.dumps(
            {
                "sender": sender_obj,
                "to": [{"email": to}],
                "subject": subject,
                "htmlContent": html_body,
                "textContent": text_body,
            }
        ).encode("utf-8")

        req = urllib_request.Request(
            self.api_url,
            data=payload,
            method="POST",
            headers={
                "accept": "application/json",
                "content-type": "application/json",
                "api-key": self.api_key,
            },
        )
        try:
            with urllib_request.urlopen(req, timeout=self.timeout) as resp:
                if resp.status < 200 or resp.status >= 300:
                    logger.warning("Brevo HTTPS API returned unexpected status=%s", resp.status)
                    raise EmailDeliveryError("Unable to send email right now.")
        except urllib_error.HTTPError as exc:
            status = getattr(exc, "code", 0)
            if status in {401, 403}:
                logger.error("Brevo HTTPS API authentication failed (status=%s)", status)
            elif status == 429:
                logger.warning("Brevo HTTPS API rate limit reached (status=429)")
            else:
                logger.warning("Brevo HTTPS API delivery failed (status=%s)", status)
            raise EmailDeliveryError("Unable to send email right now.") from exc
        except (urllib_error.URLError, TimeoutError, OSError) as exc:
            # Never blindly retry on ambiguous network/timeout failures to avoid duplicate emails.
            logger.warning("Brevo HTTPS API request error (%s)", type(exc).__name__)
            raise EmailDeliveryError("Unable to send email right now.") from exc


def get_memory_outbox() -> MemoryEmailTransport:
    """Return the app-scoped in-memory outbox (creating it if needed)."""
    outbox = current_app.extensions.get("memory_email_transport")
    if outbox is None:
        outbox = MemoryEmailTransport()
        current_app.extensions["memory_email_transport"] = outbox
    return outbox


def _resolve_transport() -> EmailTransport:
    """Select the active email transport while enforcing production safety."""
    is_testing = bool(current_app.config.get("TESTING"))
    is_production = current_app.config.get("FLASK_ENV") == "production" and not is_testing
    mail_enabled = bool(current_app.config.get("MAIL_ENABLED"))
    configured_transport = str(current_app.config.get("MAIL_TRANSPORT") or "").strip().lower()

    if is_production:
        if configured_transport == "memory":
            raise EmailDeliveryError("In-memory test email transport cannot be used in production.")
        if not mail_enabled:
            raise EmailDeliveryError("Production email delivery is not enabled.")
        if configured_transport == "brevo":
            return BrevoHttpEmailTransport(
                api_key=str(current_app.config.get("BREVO_API_KEY") or ""),
                api_url=str(
                    current_app.config.get("BREVO_API_URL")
                    or "https://api.brevo.com/v3/smtp/email"
                ),
                timeout=int(current_app.config.get("MAIL_TIMEOUT_SECONDS") or 10),
            )
        return SmtpEmailTransport(
            host=str(current_app.config.get("MAIL_SERVER") or ""),
            port=int(current_app.config.get("MAIL_PORT") or 587),
            username=str(current_app.config.get("MAIL_USERNAME") or ""),
            password=str(current_app.config.get("MAIL_PASSWORD") or ""),
            use_tls=bool(current_app.config.get("MAIL_USE_TLS")),
            use_ssl=bool(current_app.config.get("MAIL_USE_SSL")),
            timeout=int(current_app.config.get("MAIL_TIMEOUT_SECONDS") or 10),
        )

    if configured_transport == "brevo":
        if not mail_enabled:
            raise EmailDeliveryError("Email delivery is disabled for Brevo transport.")
        return BrevoHttpEmailTransport(
            api_key=str(current_app.config.get("BREVO_API_KEY") or ""),
            api_url=str(
                current_app.config.get("BREVO_API_URL")
                or "https://api.brevo.com/v3/smtp/email"
            ),
            timeout=int(current_app.config.get("MAIL_TIMEOUT_SECONDS") or 10),
        )

    if configured_transport == "smtp" or (mail_enabled and not is_testing):
        return SmtpEmailTransport(
            host=str(current_app.config.get("MAIL_SERVER") or "127.0.0.1"),
            port=int(current_app.config.get("MAIL_PORT") or 1025),
            username=str(current_app.config.get("MAIL_USERNAME") or ""),
            password=str(current_app.config.get("MAIL_PASSWORD") or ""),
            use_tls=bool(current_app.config.get("MAIL_USE_TLS")),
            use_ssl=bool(current_app.config.get("MAIL_USE_SSL")),
            timeout=int(current_app.config.get("MAIL_TIMEOUT_SECONDS") or 10),
        )

    if is_testing or configured_transport == "memory":
        return get_memory_outbox()

    # Non-testing development without MAIL_ENABLED explicitly set still uses SMTP to local Mailpit
    # if MAIL_TRANSPORT is unset? No, require MAIL_ENABLED or explicit memory/test config so
    # accidental silent memory fallback never masks misconfiguration.
    raise EmailDeliveryError(
        "Email delivery is disabled. Set MAIL_ENABLED=true (e.g., Mailpit on 127.0.0.1:1025)."
    )


def reserve_email_budget(*, category: str = "security") -> None:
    """Atomically reserve one slot from the persistent UTC-day email budget."""
    if not current_app.config.get("EMAIL_BUDGET_ENFORCED", True):
        return

    from app.extensions import db
    from app.models.auth_security import EmailDailyBudget

    total_limit = max(0, int(current_app.config.get("EMAIL_DAILY_TOTAL_LIMIT", 280)))
    signup_limit = max(0, int(current_app.config.get("EMAIL_DAILY_SIGNUP_LIMIT", 230)))
    # Always reserve at least 50 slots for password recovery & account security when total >= 50.
    effective_signup_limit = min(signup_limit, max(0, total_limit - 50)) if total_limit >= 50 else signup_limit
    today = datetime.now(timezone.utc).date()

    row = EmailDailyBudget.query.filter_by(budget_date=today).first()
    if row is None:
        try:
            with db.session.begin_nested():
                db.session.add(EmailDailyBudget(budget_date=today, total_sent=0, signup_sent=0, security_sent=0))
                db.session.flush()
        except IntegrityError:
            pass

    if category == "signup":
        stmt = (
            update(EmailDailyBudget)
            .where(
                EmailDailyBudget.budget_date == today,
                EmailDailyBudget.total_sent < total_limit,
                EmailDailyBudget.signup_sent < effective_signup_limit,
            )
            .values(
                total_sent=EmailDailyBudget.total_sent + 1,
                signup_sent=EmailDailyBudget.signup_sent + 1,
                updated_at=datetime.now(timezone.utc),
            )
        )
    else:
        stmt = (
            update(EmailDailyBudget)
            .where(
                EmailDailyBudget.budget_date == today,
                EmailDailyBudget.total_sent < total_limit,
            )
            .values(
                total_sent=EmailDailyBudget.total_sent + 1,
                security_sent=EmailDailyBudget.security_sent + 1,
                updated_at=datetime.now(timezone.utc),
            )
        )

    res = db.session.execute(stmt)
    if res.rowcount != 1:
        logger.warning("Persistent daily email budget exhausted (category=%s)", category)
        raise EmailBudgetExhaustedError("Daily email delivery budget has been reached.")


def send_email(
    *,
    to: str,
    subject: str,
    text_body: str,
    html_body: str,
    category: str = "security",
) -> None:
    """Send an email through the configured transport without logging sensitive payloads."""
    sender = str(
        current_app.config.get("MAIL_DEFAULT_SENDER") or "AI Study Pal <noreply@aistudypal.local>"
    )
    transport = _resolve_transport()
    reserve_email_budget(category=category)
    transport.send(
        to=to,
        sender=sender,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )
