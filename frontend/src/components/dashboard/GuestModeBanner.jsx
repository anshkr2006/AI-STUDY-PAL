import { ArrowRight, Clock, FolderUp, LogOut, Sparkles, UserPlus } from "lucide-react";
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
        className={`mb-4 rounded-2xl border px-4 py-3.5 text-xs transition-colors ${
          isPersonal
            ? "border-teal-500/35 bg-gradient-to-r from-teal-500/[0.08] via-emerald-500/[0.05] to-cyan-500/[0.07]"
            : "border-indigo-500/30 bg-gradient-to-r from-[#073DF3]/[0.08] via-indigo-500/[0.06] to-violet-500/[0.08]"
        }`}
      >
        <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0 flex-1 space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span
                style={{ color: "#FFFFFF" }}
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider shadow-sm ${
                  isPersonal
                    ? "bg-[#0F766E]"
                    : "bg-gradient-to-r from-[#073DF3] to-violet-600"
                }`}
              >
                {isPersonal ? (
                  <FolderUp className="h-3 w-3 shrink-0" aria-hidden="true" />
                ) : (
                  <Sparkles className="h-3 w-3 shrink-0" aria-hidden="true" />
                )}
                {isPersonal ? "PERSONAL DEMO WORKSPACE" : "PRELOADED SAMPLE DATA"}
              </span>
              <span className="inline-flex items-center gap-1 rounded-full border border-border-token bg-[var(--glass-bg-subtle)] px-2 py-0.5 font-mono text-[11px] font-semibold text-text-primary">
                <Clock
                  className={`h-3 w-3 shrink-0 ${
                    isPersonal ? "text-teal-600 dark:text-teal-400" : "text-accent-text"
                  }`}
                  aria-hidden="true"
                />
                {formatRemaining(remaining)} left
              </span>
            </div>

            <div className="flex flex-col gap-1 sm:flex-row sm:flex-wrap sm:items-baseline sm:gap-x-2.5">
              <h2 className="font-display text-sm font-bold text-text-primary">
                {isPersonal
                  ? "You're using your own materials"
                  : "You're exploring Guest Demo"}
              </h2>
              <p className="text-xs leading-relaxed text-text-muted">
                {isPersonal
                  ? "Your uploads and progress are temporary. Save important work before your guest session ends."
                  : "Sample subjects, study materials and academic progress are preloaded so you can explore AI Study Pal instantly."}
              </p>
            </div>

            {onSwitchWorkspace && (
              <div className="pt-0.5">
                <button
                  type="button"
                  data-testid="guest-workspace-switch-btn"
                  onClick={() => onSwitchWorkspace(isPersonal ? "sample" : "personal")}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-semibold transition cursor-pointer ${
                    isPersonal
                      ? "border-teal-500/35 bg-teal-500/10 text-teal-800 hover:bg-teal-500/20 dark:text-teal-200"
                      : "border-indigo-500/35 bg-indigo-500/10 text-indigo-800 hover:bg-indigo-500/20 dark:text-indigo-200"
                  }`}
                >
                  <span>
                    {isPersonal
                      ? "Explore Sample Workspace"
                      : "Try Your Own Materials"}
                  </span>
                  <ArrowRight className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                </button>
              </div>
            )}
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
