"""Shared email transport service supporting local Mailpit, SMTP, and isolated test outbox."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.message import EmailMessage
import logging
import smtplib
import threading
from typing import Protocol

from flask import current_app

logger = logging.getLogger(__name__)


class EmailDeliveryError(RuntimeError):
    """Raised when an email cannot be delivered cleanly."""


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
        return SmtpEmailTransport(
            host=str(current_app.config.get("MAIL_SERVER") or ""),
            port=int(current_app.config.get("MAIL_PORT") or 587),
            username=str(current_app.config.get("MAIL_USERNAME") or ""),
            password=str(current_app.config.get("MAIL_PASSWORD") or ""),
            use_tls=bool(current_app.config.get("MAIL_USE_TLS")),
            use_ssl=bool(current_app.config.get("MAIL_USE_SSL")),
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


def send_email(
    *,
    to: str,
    subject: str,
    text_body: str,
    html_body: str,
) -> None:
    """Send an email through the configured transport without logging sensitive payloads."""
    sender = str(
        current_app.config.get("MAIL_DEFAULT_SENDER") or "AI Study Pal <noreply@aistudypal.local>"
    )
    transport = _resolve_transport()
    transport.send(
        to=to,
        sender=sender,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )
