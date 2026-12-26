import {
  CheckCircle2,
  Laptop,
  LogOut,
  RefreshCw,
  ShieldCheck,
  Smartphone,
  Tablet,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useAuth } from "../../context/AuthContext";
import { useAccessibleDialog } from "../../hooks/useAccessibleDialog";
import { GlassButton, GlassCard } from "../ui";

function formatRelativeActivity(isoString) {
  if (!isoString) return "Recently active";
  const timestamp = Date.parse(isoString);
  if (!Number.isFinite(timestamp)) return "Recently active";
  const diffSeconds = Math.max(0, Math.floor((Date.now() - timestamp) / 1000));
  if (diffSeconds < 60) return "Last active just now";
  const diffMinutes = Math.floor(diffSeconds / 60);
  if (diffMinutes < 60) return `Last active ${diffMinutes}m ago`;
  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) return `Last active ${diffHours}h ago`;
  const diffDays = Math.floor(diffHours / 24);
  return `Last active ${diffDays}d ago`;
}

function formatSignedInDateTime(isoString) {
  if (!isoString) return "Unknown";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "Unknown";
  const datePart = date.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
  const timePart = date.toLocaleTimeString(undefined, {
    hour: "numeric",
    minute: "2-digit",
  });
  return `${datePart} \u00b7 ${timePart}`;
}

function formatAuthMethod(authMethod) {
  if (authMethod === "google") return "Google";
  return "Password";
}

function DeviceIcon({ category }) {
  if (category === "mobile") {
    return <Smartphone className="h-5 w-5 text-accent-text" aria-hidden="true" />;
  }
  if (category === "tablet") {
    return <Tablet className="h-5 w-5 text-accent-text" aria-hidden="true" />;
  }
  return <Laptop className="h-5 w-5 text-accent-text" aria-hidden="true" />;
}

export function DevicesSessionsCard() {
  const { listSessions, revokeSession, revokeOtherSessions } = useAuth();
  const [sessions, setSessions] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [confirmTarget, setConfirmTarget] = useState(null); // { type: "single", session } | { type: "others" }
  const [isSubmitting, setIsSubmitting] = useState(false);

  const dialogRef = useRef(null);

  const loadSessions = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const data = await listSessions();
      setSessions(Array.isArray(data?.sessions) ? data.sessions : []);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load active sessions."
      );
    } finally {
      setIsLoading(false);
    }
  }, [listSessions]);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  const otherSessionsCount = useMemo(
    () => sessions.filter((item) => !item.is_current).length,
    [sessions]
  );

  const closeModal = useCallback(() => {
    if (!isSubmitting) {
      setConfirmTarget(null);
    }
  }, [isSubmitting]);

  useAccessibleDialog({
    isOpen: Boolean(confirmTarget),
    isBusy: isSubmitting,
    containerRef: dialogRef,
    onClose: closeModal,
  });

  const handleConfirmRevoke = async () => {
    if (!confirmTarget) return;
    setIsSubmitting(true);
    setError("");
    setNotice("");
    try {
      if (confirmTarget.type === "single" && confirmTarget.session) {
        const target = confirmTarget.session;
        await revokeSession(target.id);
        setSessions((prev) => prev.filter((item) => item.id !== target.id));
        setNotice(
          `Signed out ${target.browser_name} on ${target.os_name}.`
        );
      } else if (confirmTarget.type === "others") {
        const data = await revokeOtherSessions();
        setSessions((prev) => prev.filter((item) => item.is_current));
        const count = Number(data?.revoked_count ?? 0);
        setNotice(
          count > 0
            ? `Signed out ${count} other ${count === 1 ? "session" : "sessions"}.`
            : "No other active sessions remained."
        );
      }
      setConfirmTarget(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to sign out session."
      );
      setConfirmTarget(null);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <GlassCard
        className="scroll-mt-24 p-6 space-y-5"
        data-testid="devices-sessions-card"
      >
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <ShieldCheck
                className="h-5 w-5 shrink-0 text-accent-text"
                aria-hidden="true"
              />
              <h3 className="font-display text-base font-bold text-text-primary">
                Devices &amp; Sessions
              </h3>
            </div>
            <p className="mt-1 text-sm text-text-muted">
              Review active browsers signed in to your account and sign out any device you no longer use.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <GlassButton
              type="button"
              variant="secondary"
              size="sm"
              onClick={loadSessions}
              disabled={isLoading || isSubmitting}
              aria-label="Refresh active sessions"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`}
                aria-hidden="true"
              />
              <span>Refresh</span>
            </GlassButton>
            {otherSessionsCount > 0 && (
              <GlassButton
                type="button"
                variant="danger"
                size="sm"
                data-testid="revoke-other-sessions-btn"
                onClick={() => setConfirmTarget({ type: "others" })}
                disabled={isLoading || isSubmitting}
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Sign out all other devices</span>
              </GlassButton>
            )}
          </div>
        </div>

        {notice && (
          <div
            role="status"
            data-testid="sessions-notice"
            className="flex items-center gap-2 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-4 py-3 text-sm font-medium text-emerald-800 dark:text-emerald-300"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{notice}</span>
          </div>
        )}

        {error && (
          <div
            role="alert"
            data-testid="sessions-error"
            className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm font-medium text-rose-800 dark:text-rose-300"
          >
            <span>{error}</span>
            <GlassButton
              type="button"
              variant="secondary"
              size="sm"
              onClick={loadSessions}
            >
              Try again
            </GlassButton>
          </div>
        )}

        {isLoading ? (
          <div
            className="space-y-3"
            aria-busy="true"
            aria-label="Loading active sessions"
          >
            {[0, 1].map((idx) => (
              <div
                key={idx}
                className="h-20 animate-pulse rounded-xl border border-border-token bg-[var(--glass-bg-subtle)]"
              />
            ))}
          </div>
        ) : sessions.length === 0 ? (
          <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-5 text-sm text-text-muted">
            No active sessions found.
          </div>
        ) : (
          <>
          <ul className="space-y-3" data-testid="active-sessions-list">
            {sessions.map((item) => (
              <li
                key={item.id}
                data-testid={`session-row-${item.id}`}
                className="flex flex-col gap-3 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex min-w-0 items-start gap-3">
                  <div className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-border-token bg-accent/10">
                    <DeviceIcon category={item.device_category} />
                  </div>
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-text-primary break-words">
                        {item.browser_name} on {item.os_name}
                      </span>
                      {item.is_current && (
                        <span
                          data-testid="current-session-badge"
                          className="inline-flex items-center rounded-full border border-emerald-500/35 bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 dark:text-emerald-300"
                        >
                          Current session
                        </span>
                      )}
                      <span className="inline-flex items-center rounded-full border border-border-token bg-[var(--glass-bg)] px-2.5 py-0.5 text-xs font-medium text-text-muted">
                        {formatAuthMethod(item.auth_method)}
                      </span>
                      {item.is_remembered && (
                        <span className="inline-flex items-center rounded-full border border-border-token bg-[var(--glass-bg)] px-2.5 py-0.5 text-xs font-medium text-text-muted">
                          Remembered
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-text-muted">
                      Signed in {formatSignedInDateTime(item.created_at)} &middot;{" "}
                      {formatRelativeActivity(item.last_activity_at)}
                    </p>
                  </div>
                </div>

                {!item.is_current && (
                  <div className="flex shrink-0 justify-end sm:justify-start">
                    <GlassButton
                      type="button"
                      variant="secondary"
                      size="sm"
                      data-testid={`revoke-session-${item.id}`}
                      aria-label={`Sign out ${item.browser_name} on ${item.os_name}`}
                      onClick={() =>
                        setConfirmTarget({ type: "single", session: item })
                      }
                      disabled={isSubmitting}
                    >
                      <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Sign out</span>
                    </GlassButton>
                  </div>
                )}
              </li>
            ))}
          </ul>
          {sessions.length === 1 && sessions[0]?.is_current && (
            <p
              data-testid="current-session-only-note"
              className="text-xs text-text-muted pt-1"
            >
              Only your current device is signed in to this account.
            </p>
          )}
        </>
        )}
      </GlassCard>

      {confirmTarget &&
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
              aria-labelledby="session-revoke-dialog-title"
              tabIndex={-1}
              data-testid="session-revoke-modal"
              className="w-full max-w-md rounded-2xl border border-border-token bg-[var(--glass-bg-strong)] p-6 shadow-2xl space-y-4"
            >
              <h4
                id="session-revoke-dialog-title"
                className="font-display text-lg font-bold text-text-primary"
              >
                {confirmTarget.type === "others"
                  ? "Sign out all other devices?"
                  : "Sign out this session?"}
              </h4>
              <p className="text-sm text-text-muted">
                {confirmTarget.type === "others"
                  ? `This will immediately sign out ${otherSessionsCount} other active ${
                      otherSessionsCount === 1 ? "session" : "sessions"
                    }. Your current session will stay signed in.`
                  : `${confirmTarget.session?.browser_name} on ${confirmTarget.session?.os_name} will lose access immediately and will need to sign in again.`}
              </p>
              <div className="flex flex-wrap justify-end gap-2 pt-2">
                <GlassButton
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={closeModal}
                  disabled={isSubmitting}
                >
                  Cancel
                </GlassButton>
                <GlassButton
                  type="button"
                  variant="danger"
                  size="sm"
                  data-testid="confirm-session-revoke-btn"
                  onClick={handleConfirmRevoke}
                  disabled={isSubmitting}
                >
                  {isSubmitting
                    ? "Signing out..."
                    : confirmTarget.type === "others"
                    ? "Sign out other devices"
                    : "Sign out session"}
                </GlassButton>
              </div>
            </div>
          </div>,
          document.body
        )}
    </>
  );
}
