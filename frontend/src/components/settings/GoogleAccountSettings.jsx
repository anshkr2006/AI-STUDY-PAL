import { CheckCircle2, Link2, ShieldAlert, Unlink, X } from "lucide-react";
import { useRef, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { useAccessibleDialog } from "../../hooks/useAccessibleDialog";
import { GoogleSignInButton } from "../auth/GoogleSignInButton";
import { BlueprintButton } from "../blueprint/BlueprintPrimitives";
import { PasswordField } from "../PasswordField";

/**
 * Manages Google account connection state (Connected, Available, Disabled, Only-method guard).
 */
export function GoogleAccountSettings({ user, onFeedback }) {
  const { disconnectGoogleAccount, linkGoogleAccount, refreshUser } = useAuth();
  const [disconnectOpen, setDisconnectOpen] = useState(false);
  const [linkConfirmOpen, setLinkConfirmOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [consent, setConsent] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const modalRef = useRef(null);

  const googleEnabled =
    Boolean(user?.google_auth_enabled) ||
    import.meta.env.VITE_GOOGLE_AUTH_ENABLED === "true";
  const googleConnected = Boolean(user?.google_connected);
  const hasPassword = Boolean(user?.has_password);

  useAccessibleDialog({
    isOpen: disconnectOpen || linkConfirmOpen,
    isBusy: isSubmitting,
    containerRef: modalRef,
    onClose: () => {
      setDisconnectOpen(false);
      setLinkConfirmOpen(false);
    },
  });

  const resetModalState = () => {
    setPassword("");
    setConsent(false);
    setError("");
  };

  const handleDisconnectSubmit = async (event) => {
    event.preventDefault();
    setError("");
    if (!password) {
      setError("Please enter your account password to confirm.");
      return;
    }
    if (!consent) {
      setError("Please confirm that you want to disconnect your Google account.");
      return;
    }
    setIsSubmitting(true);
    try {
      const res = await disconnectGoogleAccount({ password, consent: true });
      setDisconnectOpen(false);
      resetModalState();
      onFeedback?.({
        type: "success",
        message: res?.message || "Google account disconnected.",
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to disconnect Google account.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleLinkPasswordSubmit = async (event) => {
    event.preventDefault();
    setError("");
    if (!password || !consent) {
      setError("Enter your password and confirm linking your Google account.");
      return;
    }
    setIsSubmitting(true);
    try {
      const res = await linkGoogleAccount({ password, consent: true });
      setLinkConfirmOpen(false);
      resetModalState();
      onFeedback?.({
        type: "success",
        message: res?.message || "Google account connected.",
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to connect Google account.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-semibold text-text-primary">
              Google account
            </span>
            {googleConnected ? (
              <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/35 bg-emerald-500/12 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
                <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                Connected
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded-full border border-border-token bg-[var(--glass-bg)] px-2 py-0.5 text-[11px] font-medium text-text-muted">
                Not connected
              </span>
            )}
          </div>

          {googleConnected ? (
            <p className="text-xs text-text-muted truncate">
              Linked as{" "}
              <span className="font-medium text-text-primary">
                {user?.google_email || user?.email}
              </span>
            </p>
          ) : googleEnabled ? (
            <p className="text-xs text-text-muted">
              Connect Google for faster sign-in with your verified account.
            </p>
          ) : (
            <p className="text-xs text-text-muted">
              Google sign-in is not configured in this environment.
            </p>
          )}
        </div>

        <div className="shrink-0">
          {googleConnected ? (
            hasPassword ? (
              <BlueprintButton
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => {
                  resetModalState();
                  setDisconnectOpen(true);
                }}
              >
                <Unlink className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Disconnect</span>
              </BlueprintButton>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/35 bg-amber-500/10 px-2.5 py-1.5 text-[11px] font-medium text-amber-700 dark:text-amber-300">
                <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>Set a password before disconnecting</span>
              </span>
            )
          ) : googleEnabled ? (
            <div className="flex flex-col items-start sm:items-end gap-1">
              <GoogleSignInButton
                mode="signin"
                variant="settings"
                showDivider={false}
                onSuccess={async () => {
                  await refreshUser();
                  onFeedback?.({
                    type: "success",
                    message: "Google account connected.",
                  });
                }}
                onLinkRequired={() => {
                  resetModalState();
                  setLinkConfirmOpen(true);
                }}
                onError={(msg) => {
                  onFeedback?.({
                    type: "error",
                    message: msg || "Google connection failed.",
                  });
                }}
              />
            </div>
          ) : null}
        </div>
      </div>

      {/* Disconnect confirmation modal */}
      {disconnectOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="disconnect-google-title"
        >
          <div
            ref={modalRef}
            tabIndex={-1}
            className="glass-surface-elevated w-full max-w-md rounded-2xl border border-border-token p-5 sm:p-6 shadow-2xl"
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3
                  id="disconnect-google-title"
                  className="font-display text-lg font-semibold text-text-primary"
                >
                  Disconnect Google account
                </h3>
                <p className="mt-1 text-xs text-text-muted">
                  Confirm with your password. You will still be able to sign in using your email and password.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setDisconnectOpen(false)}
                disabled={isSubmitting}
                aria-label="Close disconnect dialog"
                className="rounded-lg border border-border-token p-1.5 text-text-muted hover:text-text-primary cursor-pointer"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            <form onSubmit={handleDisconnectSubmit} className="mt-4 space-y-4">
              {error && (
                <div
                  role="alert"
                  className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2 text-xs text-rose-600 dark:text-rose-300"
                >
                  {error}
                </div>
              )}

              <PasswordField
                id="disconnect-google-password"
                label="Account password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                placeholder="Enter your password"
                required
              />

              <label className="flex items-start gap-2.5 text-xs text-text-muted cursor-pointer">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  className="mt-0.5 h-4 w-4 rounded border-border-token accent-[var(--accent)]"
                />
                <span>
                  I understand my Google sign-in link will be removed from this account.
                </span>
              </label>

              <div className="flex items-center justify-end gap-2.5 pt-2">
                <BlueprintButton
                  type="button"
                  variant="secondary"
                  onClick={() => setDisconnectOpen(false)}
                  disabled={isSubmitting}
                >
                  Cancel
                </BlueprintButton>
                <BlueprintButton
                  type="submit"
                  variant="danger"
                  disabled={isSubmitting}
                >
                  {isSubmitting ? "Disconnecting..." : "Disconnect Google"}
                </BlueprintButton>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Link confirmation modal when Google challenge returns LINK_REQUIRED */}
      {linkConfirmOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="link-google-title"
        >
          <div
            ref={modalRef}
            tabIndex={-1}
            className="glass-surface-elevated w-full max-w-md rounded-2xl border border-border-token p-5 sm:p-6 shadow-2xl"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-2">
                <Link2 className="h-4.5 w-4.5 text-accent-text" aria-hidden="true" />
                <h3
                  id="link-google-title"
                  className="font-display text-lg font-semibold text-text-primary"
                >
                  Confirm Google account link
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setLinkConfirmOpen(false)}
                disabled={isSubmitting}
                aria-label="Close link dialog"
                className="rounded-lg border border-border-token p-1.5 text-text-muted hover:text-text-primary cursor-pointer"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            <form onSubmit={handleLinkPasswordSubmit} className="mt-4 space-y-4">
              {error && (
                <div
                  role="alert"
                  className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2 text-xs text-rose-600 dark:text-rose-300"
                >
                  {error}
                </div>
              )}

              <PasswordField
                id="link-google-password"
                label="Account password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                placeholder="Confirm with your password"
                required
              />

              <label className="flex items-start gap-2.5 text-xs text-text-muted cursor-pointer">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  className="mt-0.5 h-4 w-4 rounded border-border-token accent-[var(--accent)]"
                />
                <span>
                  I authorize linking my Google identity to this AI Study Pal account.
                </span>
              </label>

              <div className="flex items-center justify-end gap-2.5 pt-2">
                <BlueprintButton
                  type="button"
                  variant="secondary"
                  onClick={() => setLinkConfirmOpen(false)}
                  disabled={isSubmitting}
                >
                  Cancel
                </BlueprintButton>
                <BlueprintButton
                  type="submit"
                  variant="primary"
                  disabled={isSubmitting}
                >
                  {isSubmitting ? "Connecting..." : "Connect Google"}
                </BlueprintButton>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
