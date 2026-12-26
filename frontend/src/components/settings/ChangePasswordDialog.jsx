import { KeyRound, MailCheck, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { useAccessibleDialog } from "../../hooks/useAccessibleDialog";
import { OtpCodeInput } from "../auth/OtpCodeInput";
import { ResendCountdownButton } from "../auth/ResendCountdownButton";
import { BlueprintButton } from "../blueprint/BlueprintPrimitives";
import { PasswordField } from "../PasswordField";
import { PasswordMatchIndicator } from "../PasswordMatchIndicator";
import { PasswordStrengthMeter } from "../PasswordStrengthMeter";

/**
 * Dialog for changing an existing password or setting a password for Google-only accounts
 * (which requires fresh email OTP identity verification).
 */
export function ChangePasswordDialog({
  isOpen,
  hasPassword = true,
  userContext,
  onClose,
  onSuccess,
}) {
  const { changePassword, sendSetPasswordOtp } = useAuth();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [maskedEmail, setMaskedEmail] = useState("");
  const [cooldown, setCooldown] = useState(60);
  const [isSendingOtp, setIsSendingOtp] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const dialogRef = useRef(null);

  useAccessibleDialog({
    isOpen,
    isBusy: isSubmitting,
    containerRef: dialogRef,
    onClose,
  });

  useEffect(() => {
    if (!isOpen) return undefined;
    setCurrentPassword("");
    setNewPassword("");
    setConfirmPassword("");
    setOtp("");
    setOtpSent(false);
    setMaskedEmail("");
    setError("");
    setNotice("");
    return undefined;
  }, [isOpen]);

  const handleSendSetPasswordOtp = async () => {
    setError("");
    setNotice("");
    setIsSendingOtp(true);
    try {
      const res = await sendSetPasswordOtp();
      setOtpSent(true);
      setMaskedEmail(res?.masked_email || userContext?.email || "");
      setCooldown(res?.resend_available_in ?? 60);
      setNotice(res?.message || "A 6-digit verification code has been sent to your email.");
      return res?.resend_available_in ?? 60;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send verification code.");
      return 0;
    } finally {
      setIsSendingOtp(false);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    if (hasPassword && !currentPassword) {
      setError("Please enter your current password.");
      return;
    }
    if (!hasPassword && otp.length !== 6) {
      setError("Verify your identity with the 6-digit email code before setting a password.");
      return;
    }
    if (newPassword.length < 8) {
      setError("New password must be at least 8 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New password and confirmation do not match.");
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await changePassword({
        currentPassword: hasPassword ? currentPassword : "",
        newPassword,
        confirmPassword,
        otp: hasPassword ? "" : otp,
      });
      onSuccess?.(res?.message || "Password updated.");
      onClose?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update password.");
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="change-password-dialog-title"
    >
      <div
        ref={dialogRef}
        tabIndex={-1}
        className="glass-surface-elevated w-full max-w-md rounded-2xl border border-border-token p-5 sm:p-6 shadow-2xl max-h-[90vh] overflow-y-auto"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-accent/25 bg-accent-soft text-accent-text">
              <KeyRound className="h-4.5 w-4.5" aria-hidden="true" />
            </span>
            <div>
              <h3
                id="change-password-dialog-title"
                className="font-display text-lg font-semibold text-text-primary"
              >
                {hasPassword ? "Change password" : "Set a password"}
              </h3>
              <p className="text-xs text-text-muted">
                {hasPassword
                  ? "Changing your password signs out other active sessions."
                  : "Verify your email ownership first, then create a local password."}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isSubmitting}
            aria-label="Close password dialog"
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

          {hasPassword ? (
            <PasswordField
              id="settings-current-password"
              label="Current password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              autoComplete="current-password"
              placeholder="Enter current password"
              required
            />
          ) : (
            <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3.5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <MailCheck className="h-4 w-4 text-accent-text shrink-0" aria-hidden="true" />
                  <span className="text-xs font-semibold text-text-primary">
                    Fresh identity verification
                  </span>
                </div>
                {!otpSent && (
                  <BlueprintButton
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={handleSendSetPasswordOtp}
                    disabled={isSendingOtp || isSubmitting}
                  >
                    {isSendingOtp ? "Sending..." : "Send email code"}
                  </BlueprintButton>
                )}
              </div>

              {otpSent ? (
                <div className="space-y-2.5">
                  <p className="text-[11px] text-text-muted">
                    Enter the 6-digit code sent to{" "}
                    <span className="font-medium text-text-primary">{maskedEmail}</span>
                  </p>
                  <OtpCodeInput
                    id="set-password-otp"
                    value={otp}
                    onChange={setOtp}
                    disabled={isSubmitting}
                    error={error}
                    ariaLabel="6-digit set-password verification code"
                  />
                  <ResendCountdownButton
                    initialSeconds={cooldown}
                    onResend={handleSendSetPasswordOtp}
                    isLoading={isSendingOtp}
                    disabled={isSubmitting}
                  />
                </div>
              ) : (
                <p className="text-[11px] text-text-muted">
                  For your security, send a one-time verification code to your email before creating a password.
                </p>
              )}
            </div>
          )}

          <div>
            <PasswordField
              id="settings-new-password"
              label="New password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              autoComplete="new-password"
              placeholder="At least 8 characters"
              required
              minLength={8}
            />
            <div className="mt-2">
              <PasswordStrengthMeter
                id="settings-password-strength"
                password={newPassword}
                userContext={userContext}
              />
            </div>
          </div>

          <div>
            <PasswordField
              id="settings-confirm-password"
              label="Confirm new password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              autoComplete="new-password"
              placeholder="Re-enter new password"
              required
              minLength={8}
            />
            <PasswordMatchIndicator
              password={newPassword}
              confirmPassword={confirmPassword}
            />
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-2">
            <BlueprintButton
              type="button"
              variant="secondary"
              onClick={onClose}
              disabled={isSubmitting}
            >
              Cancel
            </BlueprintButton>
            <BlueprintButton
              type="submit"
              variant="primary"
              disabled={
                isSubmitting ||
                (hasPassword ? !currentPassword : otp.length !== 6) ||
                newPassword.length < 8 ||
                newPassword !== confirmPassword
              }
            >
              {isSubmitting
                ? "Updating..."
                : hasPassword
                ? "Update Password"
                : "Set Password"}
            </BlueprintButton>
          </div>
        </form>
      </div>
    </div>
  );
}
