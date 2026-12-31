import { Clock, LogOut, Sparkles, UserPlus } from "lucide-react";
import { useEffect, useState } from "react";
import { BlueprintButton, BlueprintPanel } from "../blueprint/BlueprintPrimitives";

function formatRemaining(seconds) {
  const s = Math.max(0, Number(seconds) || 0);
  const mins = Math.floor(s / 60);
  const secs = s % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function GuestModeBanner({
  guestStatus,
  onCreateAccount,
  onLogIn,
  onExitDemo,
  onExpired,
}) {
  const [confirmAction, setConfirmAction] = useState(null); // "signup" | "login" | "exit" | null
  const [busy, setBusy] = useState(false);
  const [remaining, setRemaining] = useState(() => guestStatus?.remaining_seconds ?? 3600);

  useEffect(() => {
    if (!guestStatus?.expires_at) return undefined;
    const expiresMs = new Date(guestStatus.expires_at).getTime();
    const tick = () => {
      const secs = Math.max(0, Math.floor((expiresMs - Date.now()) / 1000));
      setRemaining(secs);
      if (secs <= 0) {
        onExpired?.();
      }
    };
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [guestStatus?.expires_at, onExpired]);

  const limits = guestStatus?.limits || {};
  const usage = guestStatus?.usage || {};

  const runConfirmed = async () => {
    if (busy) return;
    setBusy(true);
    try {
      if (confirmAction === "exit") {
        await onExitDemo?.();
      } else if (confirmAction === "signup") {
        await onCreateAccount?.();
      } else if (confirmAction === "login") {
        await onLogIn?.();
      }
    } finally {
      setBusy(false);
      setConfirmAction(null);
    }
  };

  return (
    <>
      <div
        data-testid="guest-mode-banner"
        className="mb-4 rounded-2xl border border-[#073DF3]/30 bg-[#073DF3]/[0.06] px-4 py-3 text-xs"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5 min-w-0">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#073DF3] px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-white">
              <Sparkles className="h-3 w-3" aria-hidden="true" />
              Guest Demo
            </span>
            <span className="inline-flex items-center gap-1 font-mono font-semibold text-text-primary">
              <Clock className="h-3.5 w-3.5 text-accent-text" aria-hidden="true" />
              {formatRemaining(remaining)} left
            </span>
            <span className="text-text-muted">
              Sample courses loaded · Temporary progress resets when demo ends.
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <BlueprintButton
              variant="secondary"
              size="sm"
              onClick={() => setConfirmAction("login")}
            >
              Log In
            </BlueprintButton>
            <BlueprintButton
              variant="primary"
              size="sm"
              onClick={() => setConfirmAction("signup")}
            >
              <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
              Create Free Account
            </BlueprintButton>
            <BlueprintButton
              variant="secondary"
              size="sm"
              onClick={() => setConfirmAction("exit")}
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              Exit Demo
            </BlueprintButton>
          </div>
        </div>

        <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-text-muted border-t border-border-token/60 pt-2">
          <span>Quizzes: <strong className="text-text-primary">{usage.quiz_attempts_used ?? 0}/{limits.quiz_attempts_max ?? 3}</strong></span>
          <span>Mock Exam: <strong className="text-text-primary">{usage.mock_exam_attempts_used ?? 0}/{limits.mock_exam_attempts_max ?? 1}</strong></span>
          <span>AI Viva: <strong className="text-text-primary">{usage.viva_sessions_used ?? 0}/{limits.viva_sessions_max ?? 1}</strong></span>
          <span>PYQ Analyses: <strong className="text-text-primary">{usage.pyq_analyses_used ?? 0}/{limits.pyq_analyses_max ?? 3}</strong></span>
          <span>Personal PDFs: <strong className="text-text-primary">{usage.extra_uploads_used ?? 0}/{limits.extra_uploads_max ?? 3}</strong> (max 5 MB)</span>
          <span>Gemini AI: <strong className="text-text-primary">{usage.gemini_requests_used ?? 0}/{limits.gemini_requests_max ?? 3}</strong></span>
        </div>
      </div>

      {confirmAction && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="guest-leave-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4"
        >
          <BlueprintPanel className="w-full max-w-md p-6 space-y-4">
            <h3 id="guest-leave-title" className="font-display text-lg font-bold text-text-primary">
              {confirmAction === "exit"
                ? "Exit Guest Demo?"
                : confirmAction === "signup"
                ? "Create a Free Account?"
                : "Log In to Your Account?"}
            </h3>
            <p className="text-sm text-text-muted leading-relaxed">
              Temporary guest progress and uploaded demo files are{" "}
              <strong className="text-text-primary">not transferred</strong> to registered accounts
              and will be discarded when leaving Guest Demo.
            </p>
            <div className="flex flex-wrap justify-end gap-2">
              <BlueprintButton
                variant="secondary"
                size="sm"
                disabled={busy}
                onClick={() => setConfirmAction(null)}
              >
                Continue Demo
              </BlueprintButton>
              <BlueprintButton
                variant="primary"
                size="sm"
                disabled={busy}
                onClick={runConfirmed}
              >
                {busy
                  ? "Closing Demo..."
                  : confirmAction === "exit"
                  ? "Discard & Exit Demo"
                  : confirmAction === "signup"
                  ? "Discard & Sign Up"
                  : "Discard & Log In"}
              </BlueprintButton>
            </div>
          </BlueprintPanel>
        </div>
      )}
    </>
  );
}
