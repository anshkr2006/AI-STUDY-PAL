import { AlertTriangle, Download, Trash2 } from "lucide-react";
import { useCallback, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { useAccessibleDialog } from "../../hooks/useAccessibleDialog";
import { FormField } from "../FormField";
import { PasswordField } from "../PasswordField";
import { GlassButton, GlassCard, GlassCheckbox, GlassInput } from "../ui";

const SUMMARY_LABELS = [
  ["subjects", "Subjects"],
  ["study_documents", "Uploaded PDFs"],
  ["quiz_attempts", "Quiz attempts"],
  ["mock_exam_attempts", "Mock exam attempts"],
  ["mistake_records", "Mistake records"],
  ["revision_cards", "Revision flashcards"],
  ["study_plans", "Study plans"],
  ["viva_sessions", "AI Viva sessions"],
  ["mentor_conversations", "AI Mentor chats"],
  ["active_sessions", "Active sessions"],
];

export function DangerZoneCard() {
  const {
    user,
    getDeletionSummary,
    requestDeleteOtp,
    exportAccountData,
    deleteAccount,
  } = useAuth();
  const navigate = useNavigate();

  const [isOpen, setIsOpen] = useState(false);
  const [step, setStep] = useState(1); // 1 = summary, 2 = verify & DELETE
  const [summary, setSummary] = useState(null);
  const [isLoadingSummary, setIsLoadingSummary] = useState(false);

  const [acknowledge, setAcknowledge] = useState(false);
  const [confirmText, setConfirmText] = useState("");
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [otpMessage, setOtpMessage] = useState("");
  const [isSendingOtp, setIsSendingOtp] = useState(false);
  const [isExportingFirst, setIsExportingFirst] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [error, setError] = useState("");

  const dialogRef = useRef(null);
  const hasPassword = Boolean(user?.has_password);

  const resetModalState = useCallback(() => {
    setStep(1);
    setSummary(null);
    setAcknowledge(false);
    setConfirmText("");
    setPassword("");
    setOtp("");
    setOtpMessage("");
    setError("");
  }, []);

  const closeModal = useCallback(() => {
    if (!isDeleting && !isSendingOtp && !isExportingFirst) {
      setIsOpen(false);
      resetModalState();
    }
  }, [isDeleting, isSendingOtp, isExportingFirst, resetModalState]);

  useAccessibleDialog({
    isOpen,
    isBusy: isDeleting || isSendingOtp || isExportingFirst,
    containerRef: dialogRef,
    onClose: closeModal,
  });

  const openDeletionModal = async () => {
    resetModalState();
    setIsOpen(true);
    setIsLoadingSummary(true);
    try {
      const data = await getDeletionSummary();
      setSummary(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load account summary."
      );
    } finally {
      setIsLoadingSummary(false);
    }
  };

  const handleSendOtp = async () => {
    setError("");
    setIsSendingOtp(true);
    try {
      const res = await requestDeleteOtp();
      setOtpMessage(
        `Deletion code sent to ${res?.masked_email || "your registered email"}.`
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to send deletion verification code."
      );
    } finally {
      setIsSendingOtp(false);
    }
  };

  const handleExportBeforeDelete = async () => {
    setError("");
    setIsExportingFirst(true);
    try {
      const { blob, filename } = await exportAccountData({
        password: hasPassword ? password : "",
        otp: hasPassword ? "" : otp.trim(),
      });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename || "ai-study-pal-export.zip";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Enter your password or use Download My Data before deleting."
      );
    } finally {
      setIsExportingFirst(false);
    }
  };

  const handleDeleteSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setIsDeleting(true);
    try {
      await deleteAccount({
        acknowledge,
        confirmation: confirmText.trim(),
        password: hasPassword ? password : "",
        otp: hasPassword ? "" : otp.trim(),
      });
      setIsOpen(false);
      navigate("/login", { replace: true });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to delete account."
      );
    } finally {
      setIsDeleting(false);
    }
  };

  const canConfirmDelete =
    acknowledge &&
    confirmText.trim() === "DELETE" &&
    (hasPassword ? password.length > 0 : otp.trim().length >= 6);

  return (
    <>
      <GlassCard
        className="scroll-mt-24 border-rose-500/35 bg-rose-500/[0.04] p-6 space-y-4"
        data-testid="danger-zone-card"
      >
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-2.5 min-w-0">
            <AlertTriangle
              className="h-5 w-5 shrink-0 text-rose-500 mt-0.5"
              aria-hidden="true"
            />
            <div className="min-w-0">
              <h3 className="font-display text-base font-bold text-rose-600 dark:text-rose-400">
                Danger Zone
              </h3>
              <p className="mt-1 text-sm text-text-muted">
                Permanently delete your account, academic history, uploaded PDFs, and avatar. This action cannot be undone.
              </p>
            </div>
          </div>

          <div className="shrink-0">
            <GlassButton
              type="button"
              variant="danger"
              size="sm"
              data-testid="open-delete-account-btn"
              onClick={openDeletionModal}
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" />
              <span>Delete Account</span>
            </GlassButton>
          </div>
        </div>
      </GlassCard>

      {isOpen &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-sm overflow-y-auto"
            role="presentation"
          >
            <div
              ref={dialogRef}
              role="dialog"
              aria-modal="true"
              aria-labelledby="delete-account-dialog-title"
              tabIndex={-1}
              data-testid="delete-account-modal"
              className="w-full max-w-lg max-h-[90dvh] overflow-y-auto rounded-2xl border border-rose-500/35 bg-[var(--glass-bg-strong)] p-6 shadow-2xl space-y-4 my-auto"
            >
              <div className="flex items-center gap-2 text-rose-600 dark:text-rose-400">
                <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
                <h4
                  id="delete-account-dialog-title"
                  className="font-display text-lg font-bold"
                >
                  {step === 1
                    ? "Delete Account — Data Summary"
                    : "Confirm Permanent Account Deletion"}
                </h4>
              </div>

              {error && (
                <div
                  role="alert"
                  data-testid="delete-account-error"
                  className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs font-medium text-rose-800 dark:text-rose-300"
                >
                  {error}
                </div>
              )}

              {step === 1 ? (
                <div className="space-y-4">
                  <p className="text-sm text-text-muted">
                    Deleting your account will permanently erase the following records and files from live storage and sign out all devices:
                  </p>

                  {isLoadingSummary ? (
                    <div className="h-28 animate-pulse rounded-xl border border-border-token bg-[var(--glass-bg-subtle)]" />
                  ) : (
                    <div
                      data-testid="deletion-summary-counts"
                      className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-2.5 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 text-xs"
                    >
                      {SUMMARY_LABELS.map(([key, label]) => (
                        <div key={key} className="flex items-center justify-between gap-2">
                          <span className="text-text-muted">{label}</span>
                          <span className="font-semibold text-text-primary">
                            {summary?.counts?.[key] ?? 0}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}

                  <p className="text-xs text-text-muted leading-relaxed">
                    Note: Historical offline database backups (if created by the system operator) are not retroactively modified and expire on their normal rotation schedule.
                  </p>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                    <GlassButton
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        setIsOpen(false);
                        const exportBtn = document.querySelector(
                          '[data-testid="open-export-data-btn"]'
                        );
                        exportBtn?.click();
                      }}
                    >
                      <Download className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Download My Data first</span>
                    </GlassButton>

                    <div className="flex flex-wrap gap-2">
                      <GlassButton
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={closeModal}
                      >
                        Cancel
                      </GlassButton>
                      <GlassButton
                        type="button"
                        variant="danger"
                        size="sm"
                        data-testid="delete-step-continue-btn"
                        onClick={() => {
                          setError("");
                          setStep(2);
                        }}
                        disabled={isLoadingSummary}
                      >
                        Continue
                      </GlassButton>
                    </div>
                  </div>
                </div>
              ) : (
                <form onSubmit={handleDeleteSubmit} className="space-y-4">
                  {hasPassword ? (
                    <PasswordField
                      id="delete-verify-password"
                      name="password"
                      label="Verify your password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Enter your current password"
                      autoComplete="current-password"
                    />
                  ) : (
                    <div className="space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs text-text-muted">
                          Verify via dedicated account deletion OTP
                        </span>
                        <GlassButton
                          type="button"
                          variant="secondary"
                          size="sm"
                          data-testid="send-delete-otp-btn"
                          onClick={handleSendOtp}
                          disabled={isSendingOtp || isDeleting}
                        >
                          {isSendingOtp ? "Sending..." : "Send deletion code"}
                        </GlassButton>
                      </div>
                      {otpMessage && (
                        <p
                          role="status"
                          className="text-xs text-emerald-700 dark:text-emerald-300"
                        >
                          {otpMessage}
                        </p>
                      )}
                      <FormField
                        id="delete-verify-otp"
                        name="otp"
                        label="6-digit deletion verification code"
                        value={otp}
                        onChange={(e) => setOtp(e.target.value)}
                        placeholder="123456"
                        autoComplete="one-time-code"
                      />
                    </div>
                  )}

                  {hasPassword && password && (
                    <div>
                      <button
                        type="button"
                        onClick={handleExportBeforeDelete}
                        disabled={isExportingFirst || isDeleting}
                        className="inline-flex items-center gap-1.5 text-xs font-medium text-accent-text hover:underline cursor-pointer"
                      >
                        <Download className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>
                          {isExportingFirst
                            ? "Downloading archive..."
                            : "Download My Data ZIP before deleting"}
                        </span>
                      </button>
                    </div>
                  )}

                  <GlassCheckbox
                    id="delete-acknowledge-checkbox"
                    data-testid="delete-acknowledge-checkbox"
                    checked={acknowledge}
                    onChange={(e) => setAcknowledge(e.target.checked)}
                    label="I understand this permanently deletes my account and all study records."
                  />

                  <div>
                    <label
                      htmlFor="delete-confirm-input"
                      className="block text-xs font-medium text-text-primary mb-1.5"
                    >
                      Type <span className="font-mono font-bold">DELETE</span> to confirm
                    </label>
                    <GlassInput
                      id="delete-confirm-input"
                      data-testid="delete-confirm-input"
                      value={confirmText}
                      onChange={(e) => setConfirmText(e.target.value)}
                      placeholder="DELETE"
                      autoComplete="off"
                    />
                  </div>

                  <div className="flex flex-wrap justify-between gap-2 pt-2">
                    <GlassButton
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        setError("");
                        setStep(1);
                      }}
                      disabled={isDeleting}
                    >
                      Back
                    </GlassButton>
                    <div className="flex flex-wrap gap-2">
                      <GlassButton
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={closeModal}
                        disabled={isDeleting}
                      >
                        Cancel
                      </GlassButton>
                      <GlassButton
                        type="submit"
                        variant="danger"
                        size="sm"
                        data-testid="confirm-delete-account-btn"
                        disabled={!canConfirmDelete || isDeleting}
                      >
                        {isDeleting
                          ? "Deleting account..."
                          : "Permanently Delete Account"}
                      </GlassButton>
                    </div>
                  </div>
                </form>
              )}
            </div>
          </div>,
          document.body
        )}
    </>
  );
}
