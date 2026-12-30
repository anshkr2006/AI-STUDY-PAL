"""Responsive HTML and plain-text email templates for authentication flows."""

from __future__ import annotations

from datetime import datetime, timezone
from html import escape


def _base_layout(
    *,
    title: str,
    preheader: str,
    heading: str,
    body_html: str,
    security_note: str,
) -> str:
    """Wrap email content in a clean, email-client-compatible table layout."""
    safe_title = escape(title)
    safe_preheader = escape(preheader)
    safe_heading = escape(heading)
    safe_note = escape(security_note)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title}</title>
</head>
<body style="margin:0;padding:0;background-color:#eef2ff;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#0f172a;">
  <div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent;">{safe_preheader}</div>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:#eef2ff;padding:32px 16px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:560px;background-color:#ffffff;border:1px solid #dce3f0;border-radius:16px;overflow:hidden;">
          <tr>
            <td style="background-color:#073df3;padding:24px 32px;">
              <table role="presentation" cellpadding="0" cellspacing="0" border="0">
                <tr>
                  <td style="width:40px;height:40px;background-color:#ffffff;border-radius:10px;text-align:center;vertical-align:middle;font-weight:800;font-size:15px;letter-spacing:-0.04em;color:#073df3;">
                    ASP
                  </td>
                  <td style="padding-left:12px;color:#ffffff;font-size:18px;font-weight:700;letter-spacing:-0.02em;">
                    AI Study Pal
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:32px 32px 24px 32px;">
              <h1 style="margin:0 0 16px 0;font-size:22px;line-height:1.3;font-weight:700;color:#0f172a;">{safe_heading}</h1>
              {body_html}
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin-top:24px;background-color:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;">
                <tr>
                  <td style="padding:14px 16px;font-size:13px;line-height:1.5;color:#475569;">
                    <strong style="color:#0f172a;">Security notice:</strong> {safe_note}
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:18px 32px 24px 32px;border-top:1px solid #e2e8f0;font-size:12px;line-height:1.5;color:#64748b;">
              Sent by AI Study Pal &middot; Offline-first adaptive academic companion.<br />
              This is an automated security message. Please do not reply to this email.
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def render_verification_otp_email(
    *,
    name: str,
    otp_code: str,
    expires_minutes: int = 10,
) -> tuple[str, str, str]:
    """Build subject, plain-text, and HTML bodies for signup email OTP verification."""
    display_name = (name or "Student").strip() or "Student"
    safe_name = escape(display_name)
    safe_code = escape(otp_code)
    subject = "Verify your email address — AI Study Pal"

    text_body = (
        f"Hi {display_name},\n\n"
        "Use the verification code below to verify your email address and activate your AI Study Pal account:\n\n"
        f"    {otp_code}\n\n"
        f"This code expires in {expires_minutes} minutes and can only be used once.\n\n"
        "If you did not create an AI Study Pal account, you can safely ignore this email.\n\n"
        "— AI Study Pal"
    )

    body_html = f"""
      <p style="margin:0 0 16px 0;font-size:15px;line-height:1.6;color:#334155;">
        Hi {safe_name},
      </p>
      <p style="margin:0 0 20px 0;font-size:15px;line-height:1.6;color:#334155;">
        Enter this 6-digit verification code to confirm your email address and activate your AI Study Pal account:
      </p>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 20px 0;">
        <tr>
          <td align="center" style="background-color:#f1f5ff;border:1px solid #c7d6ff;border-radius:12px;padding:18px 16px;">
            <span style="font-family:'Courier New',Courier,monospace;font-size:32px;font-weight:700;letter-spacing:8px;color:#073df3;">
              {safe_code}
            </span>
          </td>
        </tr>
      </table>
      <p style="margin:0;font-size:14px;line-height:1.6;color:#475569;">
        This code expires in <strong>{expires_minutes} minutes</strong> and works for a single verification attempt.
      </p>
    """

    html_body = _base_layout(
        title=subject,
        preheader=f"Your AI Study Pal verification code is {otp_code}.",
        heading="Verify your email address",
        body_html=body_html,
        security_note="Never share this code with anyone. If you did not request this registration, you can safely ignore this message.",
    )
    return subject, text_body, html_body


def render_password_reset_email(
    *,
    name: str,
    reset_url: str,
    expires_minutes: int = 15,
) -> tuple[str, str, str]:
    """Build subject, plain-text, and HTML bodies for password reset requests."""
    display_name = (name or "Student").strip() or "Student"
    safe_name = escape(display_name)
    safe_url = escape(reset_url, quote=True)
    subject = "Reset your password — AI Study Pal"

    text_body = (
        f"Hi {display_name},\n\n"
        "We received a request to reset your AI Study Pal password.\n\n"
        f"Open the link below to choose a new password (expires in {expires_minutes} minutes):\n"
        f"{reset_url}\n\n"
        "This link can only be used once. If you did not request a password reset, "
        "no changes were made to your account and you can ignore this email.\n\n"
        "— AI Study Pal"
    )

    body_html = f"""
      <p style="margin:0 0 16px 0;font-size:15px;line-height:1.6;color:#334155;">
        Hi {safe_name},
      </p>
      <p style="margin:0 0 22px 0;font-size:15px;line-height:1.6;color:#334155;">
        We received a request to reset the password for your AI Study Pal account. Click the button below to choose a new password:
      </p>
      <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 22px 0;">
        <tr>
          <td align="center" style="background-color:#073df3;border-radius:999px;">
            <a href="{safe_url}" target="_blank" rel="noopener noreferrer" style="display:inline-block;padding:13px 26px;font-size:14px;font-weight:600;color:#ffffff;text-decoration:none;">
              Reset Password
            </a>
          </td>
        </tr>
      </table>
      <p style="margin:0 0 12px 0;font-size:14px;line-height:1.6;color:#475569;">
        This link expires in <strong>{expires_minutes} minutes</strong> and can only be used once.
      </p>
      <p style="margin:0;font-size:12px;line-height:1.5;color:#64748b;word-break:break-all;">
        If the button does not work, copy and paste this URL into your browser:<br />
        <a href="{safe_url}" style="color:#073df3;text-decoration:underline;">{safe_url}</a>
      </p>
    """

    html_body = _base_layout(
        title=subject,
        preheader=f"Reset your AI Study Pal password (expires in {expires_minutes} minutes).",
        heading="Reset your password",
        body_html=body_html,
        security_note="If you did not request a password reset, you can safely ignore this email. Your existing password will remain unchanged.",
    )
    return subject, text_body, html_body


def render_password_changed_email(
    *,
    name: str,
    changed_at: datetime | None = None,
) -> tuple[str, str, str]:
    """Build subject, plain-text, and HTML bodies confirming a password change."""
    display_name = (name or "Student").strip() or "Student"
    safe_name = escape(display_name)
    timestamp = (changed_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    formatted_time = timestamp.strftime("%Y-%m-%d %H:%M UTC")
    subject = "Your password has been changed — AI Study Pal"

    text_body = (
        f"Hi {display_name},\n\n"
        f"Your AI Study Pal password was changed on {formatted_time}.\n"
        "All previous active sessions have been signed out for your security.\n\n"
        "If you did not make this change, please reset your password immediately.\n\n"
        "— AI Study Pal"
    )

    body_html = f"""
      <p style="margin:0 0 16px 0;font-size:15px;line-height:1.6;color:#334155;">
        Hi {safe_name},
      </p>
      <p style="margin:0 0 16px 0;font-size:15px;line-height:1.6;color:#334155;">
        This is a confirmation that the password for your AI Study Pal account was changed on <strong>{escape(formatted_time)}</strong>.
      </p>
      <p style="margin:0;font-size:14px;line-height:1.6;color:#475569;">
        For your protection, all previous signed-in sessions across devices have been signed out.
      </p>
    """

    html_body = _base_layout(
        title=subject,
        preheader="Your AI Study Pal password was updated.",
        heading="Your password has been changed",
        body_html=body_html,
        security_note="If you did not authorize this change, use Forgot Password on the sign-in page immediately to secure your account.",
    )
    return subject, text_body, html_body


def render_security_verification_email(
    *,
    name: str,
    otp_code: str,
    action_label: str = "verify your account security action",
    expires_minutes: int = 10,
) -> tuple[str, str, str]:
    """Build subject, plain-text, and HTML bodies for existing-account security verification OTPs."""
    display_name = (name or "Student").strip() or "Student"
    safe_name = escape(display_name)
    safe_code = escape(otp_code)
    safe_action = escape(action_label)
    subject = "Security verification code — AI Study Pal"

    text_body = (
        f"Hi {display_name},\n\n"
        f"Use the security verification code below to {action_label}:\n\n"
        f"    {otp_code}\n\n"
        f"This code expires in {expires_minutes} minutes and can only be used once.\n\n"
        "If you did not initiate this action, please review your active sessions and change your password.\n\n"
        "— AI Study Pal"
    )

    body_html = f"""
      <p style="margin:0 0 16px 0;font-size:15px;line-height:1.6;color:#334155;">
        Hi {safe_name},
      </p>
      <p style="margin:0 0 20px 0;font-size:15px;line-height:1.6;color:#334155;">
        Enter this 6-digit security verification code to {safe_action}:
      </p>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 20px 0;">
        <tr>
          <td align="center" style="background-color:#f1f5ff;border:1px solid #c7d6ff;border-radius:12px;padding:18px 16px;">
            <span style="font-family:'Courier New',Courier,monospace;font-size:32px;font-weight:700;letter-spacing:8px;color:#073df3;">
              {safe_code}
            </span>
          </td>
        </tr>
      </table>
      <p style="margin:0;font-size:14px;line-height:1.6;color:#475569;">
        This code expires in <strong>{expires_minutes} minutes</strong> and works for a single verification attempt.
      </p>
    """

    html_body = _base_layout(
        title=subject,
        preheader=f"Your AI Study Pal security verification code is {otp_code}.",
        heading="Security verification required",
        body_html=body_html,
        security_note="Never share this code with anyone. If you did not request this action, revoke active sessions in Profile & Settings.",
    )
    return subject, text_body, html_body
