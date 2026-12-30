# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in **AI Study Pal**, please report it responsibly through GitHub's private security advisory or by opening a minimal non-disclosing issue asking to coordinate privately. **Do not** post exploits, credentials, or sensitive payloads in public issues.

## Security Architecture Highlights

- **Authentication & Sessions:** Server-backed `AuthSession` tracking, `HttpOnly` / `SameSite=Lax` cookies (`Secure` in production), single-use 256-bit password reset tokens, keyed-HMAC email OTPs, and `X-CSRFToken` validation on all state-changing routes.
- **Data Isolation:** Strict per-user `user_id` ownership filtering across all API endpoints and private file/avatar storage (`backend/instance/uploads/`, `backend/instance/avatars/`).
- **Untrusted Input Handling:** Uploaded PDF text is treated as untrusted data; external Gemini API calls are strictly opt-in (`external_ai_consent`) with per-user and global daily quotas.
- **Production Secrets:** Never commit `.env` files, `SECRET_KEY`, `AUTH_OTP_HMAC_SECRET`, `DATABASE_URL`, or `GEMINI_API_KEY`.
