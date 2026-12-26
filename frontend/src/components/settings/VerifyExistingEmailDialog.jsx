import { MailCheck, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { useAccessibleDialog } from "../../hooks/useAccessibleDialog";
import { OtpCodeInput } from "../auth/OtpCodeInput";
import { ResendCountdownButton } from "../auth/ResendCountdownButton";
import { BlueprintButton } from "../blueprint/BlueprintPrimitives";

/**
 * Dialog to verify the authenticated user's existing unverified email via 6-digit OTP.
 */
export function VerifyExistingEmailDialog({
  isOpen,
  email = "",
  onClose,
  onVerified,
}) {
  const { sendExistingEmailOtp, confirmExistingEmailOtp } = useAuth();
  const [otp, setOtp] = useState("");
  const [maskedEmail, setMaskedEmail] = useState("");
  const [cooldown, setCooldown] = useState(60);
  const [isSending, setIsSending] = useState(false);
  const [isVerifying, setIsVerifying] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const dialogRef = useRef(null);

  useAccessibleDialog({
    isOpen,
    isBusy: isVerifying,
    containerRef: dialogRef,
    onClose,
  });

  useEffect(() => {
    if (!isOpen) return undefined;
    let active = true;
    setOtp("");
    setError("");
    setNotice("");
    setIsSending(true);
    sendExistingEmailOtp()
      .then((res) => {
        if (!active) return;
        setMaskedEmail(res?.masked_email || email);
        setCooldown(res?.resend_available_in ?? 60);
        setNotice(res?.message || "A 6-digit verification code has been sent.");
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to send verification code.");
      })
      .finally(() => {
        if (active) setIsSending(false);
      });
    return () => {
      active = false;
    };
  }, [isOpen, email, sendExistingEmailOtp]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === "Escape" && !isVerifying) {
        onClose?.();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, isVerifying, onClose]);

  const handleResend = async () => {
    setError("");
    setIsSending(true);
    try {
      const res = await sendExistingEmailOtp();
      setMaskedEmail(res?.masked_email || email);
      setNotice(res?.message || "A fresh verification code has been sent.");
      return res?.resend_available_in ?? 60;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to resend code.");
      return 0;
    } finally {
      setIsSending(false);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (otp.length !== 6 || isVerifying) return;
    setError("");
    setIsVerifying(true);
    try {
      const res = await confirmExistingEmailOtp({ otp });
      onVerified?.(res?.message || "Your email address is now verified.");
      onClose?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid or expired verification code.");
    } finally {
      setIsVerifying(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="verify-existing-email-title"
    >
      <div
        ref={dialogRef}
        tabIndex={-1}
        className="glass-surface-elevated w-full max-w-md rounded-2xl border border-border-token p-5 sm:p-6 shadow-2xl"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-accent/25 bg-accent-soft text-accent-text">
              <MailCheck className="h-4.5 w-4.5" aria-hidden="true" />
            </span>
            <div>
              <h3
                id="verify-existing-email-title"
                className="font-display text-lg font-semibold text-text-primary"
              >
                Verify email address
              </h3>
              <p className="text-xs text-text-muted">
                Enter the 6-digit code sent to{" "}
                <span className="font-medium text-text-primary">{maskedEmail || email}</span>
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isVerifying}
            aria-label="Close email verification dialog"
            className="rounded-lg border border-border-token p-1.5 text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary transition cursor-pointer disabled:opacity-50"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {notice && !error && (
            <div
              role="status"
              className="rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-3.5 py-2 text-xs text-emerald-700 dark:text-emerald-300"
            >
              {notice}
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2 text-xs text-rose-600 dark:text-rose-300"
            >
              {error}
            </div>
          )}

          <OtpCodeInput
            id="existing-email-otp"
            value={otp}
            onChange={setOtp}
            disabled={isVerifying}
            error={error}
          />

          <div className="flex items-center justify-between pt-1">
            <ResendCountdownButton
              initialSeconds={cooldown}
              onResend={handleResend}
              isLoading={isSending}
              disabled={isVerifying}
            />
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-2">
            <BlueprintButton
              type="button"
              variant="secondary"
              onClick={onClose}
              disabled={isVerifying}
            >
              Cancel
            </BlueprintButton>
            <BlueprintButton
              type="submit"
              variant="primary"
              disabled={otp.length !== 6 || isVerifying}
            >
              {isVerifying ? "Verifying..." : "Verify Email"}
            </BlueprintButton>
          </div>
        </form>
      </div>
    </div>
  );
}
