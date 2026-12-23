import { AlertCircle, Check } from "lucide-react";

/**
 * Compact real-time confirmation matching indicator.
 * Renders nothing when confirmPassword is empty (no premature mismatch warning)
 * and never reports a match when both fields are empty.
 */
export function PasswordMatchIndicator({ password = "", confirmPassword = "" }) {
  if (!confirmPassword) {
    return null;
  }

  const isMatch = Boolean(password) && password === confirmPassword;

  return (
    <p
      role="status"
      aria-live="polite"
      data-testid="password-match-indicator"
      className={`mt-1.5 flex items-center gap-1.5 text-xs font-medium ${
        isMatch
          ? "text-emerald-700 dark:text-emerald-400"
          : "text-rose-600 dark:text-rose-400"
      }`}
    >
      {isMatch ? (
        <>
          <Check className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>Passwords match</span>
        </>
      ) : (
        <>
          <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>Passwords do not match</span>
        </>
      )}
    </p>
  );
}
