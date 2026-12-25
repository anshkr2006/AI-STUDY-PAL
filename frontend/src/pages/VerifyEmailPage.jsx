import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AuthLayout } from "../components/AuthLayout";
import { OtpCodeInput } from "../components/auth/OtpCodeInput";
import { ResendCountdownButton } from "../components/auth/ResendCountdownButton";
import { FormField } from "../components/FormField";
import { useAuth } from "../context/AuthContext";

function maskEmailFallback(email) {
  const clean = String(email || "").trim().toLowerCase();
  const [local, domain] = clean.split("@");
  if (!local || !domain) return clean || "your email";
  if (local.length <= 2) return `${local[0]}*@${domain}`;
  return `${local[0]}***${local[local.length - 1]}@${domain}`;
}

export function VerifyEmailPage() {
  const { verifyEmail, resendOtp } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const initialEmail = location.state?.email || "";
  const [email, setEmail] = useState(initialEmail);
  const [otp, setOtp] = useState("");
  const [serverError, setServerError] = useState("");
  const [statusMessage, setStatusMessage] = useState("");
  const [isExpired, setIsExpired] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isResending, setIsResending] = useState(false);

  const maskedEmail =
    location.state?.maskedEmail ||
    (initialEmail ? maskEmailFallback(initialEmail) : "");
  const initialCooldown = location.state?.cooldownSeconds ?? 60;

  const handleSubmit = async (event) => {
    event.preventDefault();
    setServerError("");
    setStatusMessage("");

    const cleanEmail = email.trim().toLowerCase();
    if (!cleanEmail) {
      setServerError("Enter the email address you used to register.");
      return;
    }
    if (otp.length !== 6) {
      setServerError("Enter the 6-digit verification code from your email.");
      return;
    }

    setIsSubmitting(true);
    try {
      await verifyEmail({ email: cleanEmail, otp });
      navigate("/login", {
        replace: true,
        state: {
          registeredMessage: "Email verified successfully. Please sign in.",
        },
      });
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Unable to verify your code right now.";
      setServerError(msg);
      if (msg.toLowerCase().includes("expired")) {
        setIsExpired(true);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleResend = async () => {
    const cleanEmail = email.trim().toLowerCase();
    if (!cleanEmail) {
      setServerError("Enter your email address before requesting a new code.");
      return 0;
    }
    setServerError("");
    setStatusMessage("");
    setIsExpired(false);
    setIsResending(true);
    try {
      const data = await resendOtp({ email: cleanEmail });
      setOtp("");
      setStatusMessage("A new 6-digit verification code has been sent.");
      return data?.resend_available_in ?? 60;
    } catch (err) {
      setServerError(
        err instanceof Error ? err.message : "Unable to resend code right now."
      );
      return err?.retry_after || 0;
    } finally {
      setIsResending(false);
    }
  };

  return (
    <AuthLayout
      variant="signup"
      eyebrow="Email verification"
      title="Verify your email address"
      subtitle={
        maskedEmail
          ? `Enter the 6-digit code sent to ${maskedEmail}.`
          : "Enter the 6-digit verification code sent to your email."
      }
      footer={
        <>
          Need to use a different email?{" "}
          <Link
            to="/signup"
            className="font-semibold text-accent-text hover:underline transition"
          >
            Change email
          </Link>{" "}
          &middot;{" "}
          <Link
            to="/login"
            className="font-semibold text-accent-text hover:underline transition"
          >
            Back to sign in
          </Link>
        </>
      }
    >
      {statusMessage && (
        <div
          role="status"
          className="mb-5 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-4 py-3 text-sm font-medium text-emerald-800 dark:text-emerald-300"
        >
          {statusMessage}
        </div>
      )}

      {serverError && (
        <div
          role="alert"
          data-testid="verify-otp-error"
          className="mb-5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm font-medium text-rose-800 dark:text-rose-300"
        >
          <p>{serverError}</p>
          {isExpired && (
            <p className="mt-1 text-xs opacity-90">
              Use &ldquo;Resend verification code&rdquo; below to request a fresh code.
            </p>
          )}
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate className="space-y-5">
        {!initialEmail && (
          <FormField
            id="verify-email"
            name="email"
            label="Email address"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="username"
            placeholder="student@university.edu"
            required
          />
        )}

        <div>
          <label
            htmlFor="verify-otp-code"
            className="mb-2 block text-xs font-semibold uppercase tracking-wider text-text-muted"
          >
            Verification code
          </label>
          <OtpCodeInput
            id="verify-otp-code"
            value={otp}
            onChange={(next) => {
              setOtp(next);
              if (serverError) setServerError("");
            }}
            disabled={isSubmitting}
          />
          <p className="mt-2 text-xs text-text-muted">
            Codes expire after 10 minutes.
          </p>
        </div>

        <button
          type="submit"
          disabled={isSubmitting || otp.length !== 6}
          className="bp-on-primary w-full flex items-center justify-center gap-2 rounded-full bg-accent px-5 py-3 text-sm font-semibold text-white shadow-[0_10px_24px_-10px_var(--accent-glow)] transition hover:bg-accent-hover disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer"
        >
          {isSubmitting && (
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
          )}
          {isSubmitting ? "Verifying code..." : "Verify & activate account"}
        </button>

        <div className="flex items-center justify-between pt-1">
          <ResendCountdownButton
            initialSeconds={initialCooldown}
            onResend={handleResend}
            isLoading={isResending}
            disabled={isSubmitting}
          />
          <Link
            to="/signup"
            className="text-xs font-semibold text-text-muted hover:text-text transition"
          >
            Change email
          </Link>
        </div>
      </form>
    </AuthLayout>
  );
}
