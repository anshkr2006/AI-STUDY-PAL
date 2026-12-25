import { useState } from "react";
import { Link } from "react-router-dom";
import { AuthLayout } from "../components/AuthLayout";
import { FormField } from "../components/FormField";
import { useAuth } from "../context/AuthContext";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function ForgotPasswordPage() {
  const { forgotPassword } = useAuth();

  const [email, setEmail] = useState("");
  const [touched, setTouched] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [serverError, setServerError] = useState("");
  const [confirmationMessage, setConfirmationMessage] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const trimmedEmail = email.trim();
  let emailError;
  if (touched || submitted) {
    if (!trimmedEmail) {
      emailError = "Email is required.";
    } else if (!EMAIL_PATTERN.test(trimmedEmail)) {
      emailError = "Enter an email address in the format you@example.com.";
    }
  }

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitted(true);
    setServerError("");

    if (!trimmedEmail || !EMAIL_PATTERN.test(trimmedEmail)) {
      return;
    }

    setIsSubmitting(true);
    try {
      const data = await forgotPassword({ email: trimmedEmail.toLowerCase() });
      setConfirmationMessage(
        data?.message ||
          "If an account exists for this email address, you will receive a password reset link shortly."
      );
    } catch (err) {
      setServerError(
        err instanceof Error
          ? err.message
          : "Unable to process password reset request right now."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthLayout
      variant="login"
      eyebrow="Password recovery"
      title="Forgot your password?"
      subtitle="Enter your account email and we will send you a single-use reset link."
      footer={
        <>
          Remember your password?{" "}
          <Link
            to="/login"
            className="font-semibold text-accent-text hover:underline transition"
          >
            Back to sign in
          </Link>
        </>
      }
    >
      {confirmationMessage && (
        <div
          role="status"
          data-testid="forgot-password-confirmation"
          className="mb-5 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-4 py-3.5 text-sm font-medium text-emerald-800 dark:text-emerald-300"
        >
          {confirmationMessage}
        </div>
      )}

      {serverError && (
        <div
          role="alert"
          className="mb-5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm font-medium text-rose-800 dark:text-rose-300"
        >
          {serverError}
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate className="space-y-5">
        <FormField
          id="forgot-email"
          name="email"
          label="Email address"
          type="email"
          value={email}
          onChange={(e) => {
            setEmail(e.target.value);
            if (serverError) setServerError("");
          }}
          onBlur={() => setTouched(true)}
          autoComplete="username"
          placeholder="student@university.edu"
          spellCheck={false}
          enterKeyHint="send"
          required
          error={emailError}
        />

        <button
          type="submit"
          disabled={isSubmitting}
          className="bp-on-primary w-full flex items-center justify-center gap-2 rounded-full bg-accent px-5 py-3 text-sm font-semibold text-white shadow-[0_10px_24px_-10px_var(--accent-glow)] transition hover:bg-accent-hover disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer"
        >
          {isSubmitting && (
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
          )}
          {isSubmitting ? "Sending reset link..." : "Send reset link"}
        </button>

        <div className="pt-1 text-center">
          <Link
            to="/login"
            className="text-xs font-semibold text-text-muted hover:text-text transition"
          >
            Back to sign in
          </Link>
        </div>
      </form>
    </AuthLayout>
  );
}
