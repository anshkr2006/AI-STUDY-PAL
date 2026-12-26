import { CheckCircle2, Download, ExternalLink, Shield } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { useAccessibleDialog } from "../../hooks/useAccessibleDialog";
import { GlassButton, GlassCard, GlassCheckbox } from "../ui";
import { PasswordField } from "../PasswordField";
import { FormField } from "../FormField";

export function DataPrivacyCard() {
  const {
    user,
    updatePreferences,
    requestExportOtp,
    exportAccountData,
  } = useAuth();

  const [consent, setConsent] = useState(
    Boolean(user?.preferences?.external_ai_consent)
  );
  const [isSavingConsent, setIsSavingConsent] = useState(false);
  const [consentNotice, setConsentNotice] = useState("");
  const [consentError, setConsentError] = useState("");

  const [exportOpen, setExportOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [otpSentMessage, setOtpSentMessage] = useState("");
  const [isSendingOtp, setIsSendingOtp] = useState(false);
  const [isExporting, setIsExporting] = useState(false);
  const [exportError, setExportError] = useState("");
  const [exportNotice, setExportNotice] = useState("");

  const dialogRef = useRef(null);
  const hasPassword = Boolean(user?.has_password);

  useEffect(() => {
    setConsent(Boolean(user?.preferences?.external_ai_consent));
  }, [user]);

  const closeModal = useCallback(() => {
    if (!isExporting && !isSendingOtp) {
      setExportOpen(false);
      setPassword("");
      setOtp("");
      setOtpSentMessage("");
      setExportError("");
    }
  }, [isExporting, isSendingOtp]);

  useAccessibleDialog({
    isOpen: exportOpen,
    isBusy: isExporting || isSendingOtp,
    containerRef: dialogRef,
    onClose: closeModal,
  });

  const handleToggleConsent = async (event) => {
    const nextValue = event.target.checked;
    setConsent(nextValue);
    setConsentError("");
    setConsentNotice("");
    setIsSavingConsent(true);
    try {
      await updatePreferences({ external_ai_consent: nextValue });
      setConsentNotice(
        nextValue
          ? "External AI processing consent enabled. You can disable it at any time."
          : "External AI processing disabled. Local offline NLP engines will be used."
      );
    } catch (err) {
      setConsent(!nextValue);
      setConsentError(
        err instanceof Error ? err.message : "Failed to update privacy preference."
      );
    } finally {
      setIsSavingConsent(false);
    }
  };

  const handleSendOtp = async () => {
    setExportError("");
    setIsSendingOtp(true);
    try {
      const res = await requestExportOtp();
      setOtpSentMessage(
        `Verification code sent to ${res?.masked_email || "your registered email"}.`
      );
    } catch (err) {
      setExportError(
        err instanceof Error ? err.message : "Unable to send verification code."
      );
    } finally {
      setIsSendingOtp(false);
    }
  };

  const handleExportSubmit = async (event) => {
    event.preventDefault();
    setExportError("");
    setExportNotice("");
    setIsExporting(true);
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

      setExportNotice("Your personal data archive download has started.");
      setExportOpen(false);
      setPassword("");
      setOtp("");
      setOtpSentMessage("");
    } catch (err) {
      setExportError(
        err instanceof Error ? err.message : "Failed to export account data."
      );
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <>
      <GlassCard
        className="scroll-mt-24 p-6 space-y-5"
        data-testid="data-privacy-card"
      >
        <div className="flex items-start gap-2.5">
          <Shield className="h-5 w-5 shrink-0 text-accent-text mt-0.5" aria-hidden="true" />
          <div>
            <h3 className="font-display text-base font-bold text-text-primary">
              Data &amp; Privacy
            </h3>
            <p className="mt-1 text-sm text-text-muted">
              Manage external AI processing consent, export your academic records and uploaded PDFs, or review our policies.
            </p>
          </div>
        </div>

        <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 space-y-3">
          <GlassCheckbox
            id="privacy-external-ai-consent"
            data-testid="external-ai-consent-checkbox"
            checked={consent}
            disabled={isSavingConsent}
            onChange={handleToggleConsent}
            label="Allow sending selected study excerpts to external AI (Google Gemini) when requested"
          />
          <p className="text-xs text-text-muted leading-relaxed pl-6">
            {consent
              ? "Enabled: when you choose external AI features in AI Mentor, Quiz, Viva, or Revision, selected study excerpts and prompts may be sent to Google Gemini within daily usage limits. Local offline study tools always remain available."
              : "Disabled by default. Study materials are processed locally on this server for gap analysis, flashcards, quizzes, and offline study help without sending content to external AI providers."}
          </p>
          {consentNotice && (
            <p
              role="status"
              data-testid="privacy-consent-notice"
              className="text-xs font-medium text-emerald-700 dark:text-emerald-300 pl-6"
            >
              {consentNotice}
            </p>
          )}
          {consentError && (
            <p
              role="alert"
              className="text-xs font-medium text-rose-700 dark:text-rose-300 pl-6"
            >
              {consentError}
            </p>
          )}
        </div>

        {exportNotice && (
          <div
            role="status"
            data-testid="export-success-notice"
            className="flex items-center gap-2 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-4 py-3 text-sm font-medium text-emerald-800 dark:text-emerald-300"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{exportNotice}</span>
          </div>
        )}

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between pt-1">
          <GlassButton
            type="button"
            variant="secondary"
            size="sm"
            data-testid="open-export-data-btn"
            onClick={() => {
              setExportError("");
              setExportOpen(true);
            }}
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            <span>Download My Data</span>
          </GlassButton>

          <div className="flex flex-wrap items-center gap-4 text-xs font-medium">
            <Link
              to="/privacy"
              className="inline-flex items-center gap-1 text-accent-text hover:underline"
            >
              <span>Privacy Policy</span>
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </Link>
            <Link
              to="/terms"
              className="inline-flex items-center gap-1 text-accent-text hover:underline"
            >
              <span>Terms of Use</span>
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </GlassCard>

      {exportOpen &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/65 p-4 backdrop-blur-sm"
            role="presentation"
          >
            <div
              ref={dialogRef}
              role="dialog"
              aria-modal="true"
              aria-labelledby="export-data-dialog-title"
              tabIndex={-1}
              data-testid="export-data-modal"
              className="w-full max-w-md max-h-[90dvh] overflow-y-auto rounded-2xl border border-border-token bg-[var(--glass-bg-strong)] p-6 shadow-2xl space-y-4"
            >
              <h4
                id="export-data-dialog-title"
                className="font-display text-lg font-bold text-text-primary"
              >
                Download My Data
              </h4>
              <p className="text-sm text-text-muted">
                Export a ZIP archive containing your profile, subjects, study notes, quiz/mock exam history, mistakes, revision cards, and uploaded PDFs. Password hashes, session tokens, and OTPs are never included.
              </p>

              {exportError && (
                <div
                  role="alert"
                  className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs font-medium text-rose-800 dark:text-rose-300"
                >
                  {exportError}
                </div>
              )}

              <form onSubmit={handleExportSubmit} className="space-y-4">
                {hasPassword ? (
                  <PasswordField
                    id="export-verify-password"
                    name="password"
                    label="Confirm your password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    autoComplete="current-password"
                  />
                ) : (
                  <div className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs text-text-muted">
                        Google-only account verification
                      </span>
                      <GlassButton
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={handleSendOtp}
                        disabled={isSendingOtp || isExporting}
                      >
                        {isSendingOtp ? "Sending..." : "Send verification code"}
                      </GlassButton>
                    </div>
                    {otpSentMessage && (
                      <p role="status" className="text-xs text-emerald-700 dark:text-emerald-300">
                        {otpSentMessage}
                      </p>
                    )}
                    <FormField
                      id="export-verify-otp"
                      name="otp"
                      label="6-digit email verification code"
                      value={otp}
                      onChange={(e) => setOtp(e.target.value)}
                      placeholder="123456"
                      autoComplete="one-time-code"
                    />
                  </div>
                )}

                <div className="flex flex-wrap justify-end gap-2 pt-2">
                  <GlassButton
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={closeModal}
                    disabled={isExporting || isSendingOtp}
                  >
                    Cancel
                  </GlassButton>
                  <GlassButton
                    type="submit"
                    variant="primary"
                    size="sm"
                    data-testid="confirm-export-data-btn"
                    disabled={
                      isExporting ||
                      (hasPassword ? !password : otp.trim().length < 6)
                    }
                  >
                    {isExporting ? "Preparing ZIP..." : "Download ZIP"}
                  </GlassButton>
                </div>
              </form>
            </div>
          </div>,
          document.body
        )}
    </>
  );
}
