import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AuthLayout } from "../components/AuthLayout";
import { PasswordField } from "../components/PasswordField";
import { PasswordMatchIndicator } from "../components/PasswordMatchIndicator";
import { PasswordStrengthMeter } from "../components/PasswordStrengthMeter";
import { useAuth } from "../context/AuthContext";
import { loadPasswordEstimator } from "../utils/passwordStrength";

function readTokenFromUrl() {
  if (typeof window === "undefined") return "";
  let extracted = "";
  const hash = window.location.hash || "";
  if (hash.startsWith("#")) {
    const params = new URLSearchParams(hash.slice(1));
    extracted = params.get("token") || "";
  }
  if (!extracted && window.location.search) {
    const searchParams = new URLSearchParams(window.location.search);
    extracted = searchParams.get("token") || "";
  }
  return extracted.trim();
}

export function ResetPasswordPage() {
  const { validateResetToken, resetPassword } = useAuth();
  const navigate = useNavigate();

  const [token] = useState(() => readTokenFromUrl());
  const [tokenStatus, setTokenStatus] = useState(() =>
    token ? "checking" : "invalid"
  );
  const [tokenError, setTokenError] = useState(() =>
    token ? "" : "This password reset link is missing or invalid."
  );

  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const [serverError, setServerError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [passwordFocused, setPasswordFocused] = useState(false);
  const [confirmFocused, setConfirmFocused] = useState(false);

  useEffect(() => {
    if (typeof window !== "undefined" && (window.location.hash || window.location.search)) {
      window.history.replaceState(null, "", window.location.pathname);
    }
  }, []);

  useEffect(() => {
    if (!token) return;
    let active = true;
    validateResetToken({ token })
      .then(() => {
        if (active) setTokenStatus("valid");
      })
      .catch((err) => {
        if (active) {
          setTokenStatus("invalid");
          setTokenError(
            err instanceof Error
              ? err.message
              : "This password reset link is invalid or has expired."
          );
        }
      });
    return () => {
      active = false;
    };
  }, [token, validateResetToken]);

  const passwordError =
    submitted && password.length < 8
      ? "Password must be at least 8 characters long."
      : undefined;
  const confirmError =
    submitted && confirmPassword !== password
      ? "Passwords do not match."
      : undefined;

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitted(true);
    setServerError("");

    if (password.length < 8 || confirmPassword !== password) {
      return;
    }

    setIsSubmitting(true);
    try {
      await resetPassword({ token, password, confirmPassword });
      navigate("/login", {
        replace: true,
        state: {
          registeredMessage:
            "Password updated successfully. Please sign in with your new password.",
        },
      });
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Unable to reset your password right now.";
      setServerError(msg);
      if (
        msg.toLowerCase().includes("expired") ||
        msg.toLowerCase().includes("invalid") ||
        msg.toLowerCase().includes("used")
      ) {
        setTokenStatus("invalid");
        setTokenError(msg);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthLayout
      variant="login"
      eyebrow="Account security"
      title="Choose a new password"
      subtitle="Set a strong new password for your AI Study Pal account."
      eyesClosed={passwordFocused || confirmFocused}
      footer={
        <>
          Back to{" "}
          <Link
            to="/login"
            className="font-semibold text-accent-text hover:underline transition"
          >
            Sign in
          </Link>
        </>
      }
    >
      {tokenStatus === "checking" && (
        <div
          role="status"
          className="rounded-xl border border-border bg-surface-elevated/60 px-4 py-5 text-sm text-text-muted"
        >
          Validating your reset link...
        </div>
      )}

      {tokenStatus === "invalid" && (
        <div className="space-y-4">
          <div
            role="alert"
            data-testid="reset-link-invalid"
            className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3.5 text-sm font-medium text-rose-800 dark:text-rose-300"
          >
            {tokenError || "This password reset link is invalid or has expired."}
          </div>
          <Link
            to="/forgot-password"
            className="bp-on-primary w-full inline-flex items-center justify-center rounded-full bg-accent px-5 py-3 text-sm font-semibold text-white shadow-[0_10px_24px_-10px_var(--accent-glow)] transition hover:bg-accent-hover"
          >
            Request a new reset link
          </Link>
        </div>
      )}

      {tokenStatus === "valid" && (
        <>
          {serverError && (
            <div
              role="alert"
              className="mb-5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm font-medium text-rose-800 dark:text-rose-300"
            >
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate className="space-y-5">
            <div>
              <PasswordField
                id="reset-password"
                name="password"
                label="New password"
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  if (serverError) setServerError("");
                }}
                onFocus={() => {
                  setPasswordFocused(true);
                  loadPasswordEstimator().catch(() => {});
                }}
                onBlur={() => setPasswordFocused(false)}
                autoComplete="new-password"
                placeholder="Create a strong password"
                aria-describedby="reset-password-strength-meter"
                enterKeyHint="next"
                required
                error={passwordError}
              />
              <PasswordStrengthMeter
                id="reset-password-strength-meter"
                password={password}
              />
            </div>

            <div>
              <PasswordField
                id="reset-confirm-password"
                name="confirm_password"
                label="Confirm new password"
                value={confirmPassword}
                onChange={(e) => {
                  setConfirmPassword(e.target.value);
                  if (serverError) setServerError("");
                }}
                onFocus={() => setConfirmFocused(true)}
                onBlur={() => setConfirmFocused(false)}
                autoComplete="new-password"
                placeholder="Re-enter your new password"
                enterKeyHint="done"
                required
                error={confirmError}
              />
              <PasswordMatchIndicator
                password={password}
                confirmPassword={confirmPassword}
              />
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="bp-on-primary w-full flex items-center justify-center gap-2 rounded-full bg-accent px-5 py-3 text-sm font-semibold text-white shadow-[0_10px_24px_-10px_var(--accent-glow)] transition hover:bg-accent-hover disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer"
            >
              {isSubmitting && (
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
              )}
              {isSubmitting ? "Updating password..." : "Update password"}
            </button>
          </form>
        </>
      )}
    </AuthLayout>
  );
}
