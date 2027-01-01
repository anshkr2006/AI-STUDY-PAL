import { Check, Clock, FolderUp, LogOut, UserPlus } from "lucide-react";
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
  workspaceMode = "sample",
  onSwitchWorkspace,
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

  const isPersonal = workspaceMode === "personal";

  return (
    <>
      <div
        data-testid="guest-mode-banner"
        data-workspace-mode={isPersonal ? "personal" : "sample"}
        className={`mb-4 rounded-2xl border bg-[var(--glass-bg-subtle)] px-3 py-3 text-xs sm:px-4 ${isPersonal ? "border-teal-500/40" : "border-border-token"}`}
      >
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-text-primary">
              <span aria-hidden="true" className="size-2 shrink-0 rounded-full bg-[#34D399]" />
              Guest Mode
            </h2>
            <span role="timer" className="flex items-center gap-1.5 border-l border-border-token pl-3 tabular-nums text-text-muted">
              <Clock className="size-3.5" aria-hidden="true" />
              {formatRemaining(remaining)} left
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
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

        <div className="mt-2 flex flex-col gap-2 lg:flex-row lg:items-center lg:justify-between">
          <p className="leading-relaxed text-text-muted">
            {isPersonal
              ? "Your uploads and progress are temporary. Save important work before your guest session ends."
              : "You’re exploring preloaded sample data."}
          </p>
          {onSwitchWorkspace && (
            <div role="group" aria-label="Guest workspace" className="grid grid-cols-2 rounded-xl border border-border-token p-1 sm:w-fit sm:shrink-0">
              {["sample", "personal"].map((mode) => {
                const selected = mode === workspaceMode;
                const Icon = selected ? Check : mode === "personal" ? FolderUp : null;
                return (
                  <button
                    key={mode}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => { if (!selected) onSwitchWorkspace(mode); }}
                    className={`flex min-h-10 items-center justify-center gap-1.5 rounded-lg px-2 py-1.5 font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent sm:min-h-9 sm:px-3 ${
                      selected
                        ? isPersonal ? "bg-teal-700 text-[#fff]" : "bg-[#2453D4] text-[#fff]"
                        : "cursor-pointer text-text-primary hover:bg-[var(--glass-bg-subtle)]"
                    }`}
                  >
                    {Icon && <Icon className="size-3.5 shrink-0" aria-hidden="true" />}
                    {mode === "sample" ? "Sample Workspace" : "Try Your Own Materials"}
                  </button>
                );
              })}
            </div>
          )}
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
