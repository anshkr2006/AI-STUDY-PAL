import { useEffect, useState } from "react";
import { RotateCw } from "lucide-react";

/**
 * Reusable resend countdown button for OTP verification.
 * UI countdowns are UX aids only; backend enforces authoritative cooldowns.
 */
export function ResendCountdownButton({
  initialSeconds = 60,
  onResend,
  isLoading = false,
  disabled = false,
}) {
  const [secondsLeft, setSecondsLeft] = useState(
    Math.max(0, Number(initialSeconds) || 0)
  );

  useEffect(() => {
    if (secondsLeft <= 0) return undefined;
    const timer = window.setInterval(() => {
      setSecondsLeft((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [secondsLeft]);

  const handleClick = async () => {
    if (secondsLeft > 0 || isLoading || disabled) return;
    const nextCooldown = await onResend?.();
    if (typeof nextCooldown === "number" && nextCooldown > 0) {
      setSecondsLeft(nextCooldown);
    }
  };

  const isLocked = secondsLeft > 0 || isLoading || disabled;

  return (
    <button
      type="button"
      onClick={handleClick}
      disabled={isLocked}
      data-testid="resend-otp-button"
      className="inline-flex items-center gap-2 text-xs font-semibold text-accent-text hover:underline disabled:no-underline disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer"
    >
      <RotateCw
        className={`h-3.5 w-3.5 ${isLoading ? "motion-safe:animate-spin" : ""}`}
        aria-hidden="true"
      />
      {isLoading ? (
        <span>Sending new code...</span>
      ) : secondsLeft > 0 ? (
        <span aria-live="polite">Resend code in {secondsLeft}s</span>
      ) : (
        <span>Resend verification code</span>
      )}
    </button>
  );
}
