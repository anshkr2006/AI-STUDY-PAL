import { useNavigate } from "react-router-dom";
import { BlueprintButton, BlueprintPanel } from "../blueprint/BlueprintPrimitives";

function fmtVal(val, suffix = "") {
  return val === null || val === undefined ? "Unavailable" : `${val}${suffix}`;
}

export function MockPerformanceSummary({ subjectId, mockSummary }) {
  const navigate = useNavigate();
  const ms = mockSummary || { finalized_attempts: 0 };
  const sidParam = subjectId ? `?subject_id=${encodeURIComponent(subjectId)}` : "";

  return (
    <BlueprintPanel className="p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-display text-base font-bold text-text-primary">
            Finalized Mock Exam Performance
          </h3>
          <p className="text-xs text-text-muted">
            Timed examination outcomes kept separate from ordinary topic practice
          </p>
        </div>
        <BlueprintButton
          variant="secondary"
          size="sm"
          onClick={() => navigate(`/dashboard/mock-exams${sidParam}`)}
        >
          Open Mock Exams
        </BlueprintButton>
      </div>

      {ms.finalized_attempts === 0 ? (
        <div className="rounded-xl border border-dashed border-border-token bg-[var(--glass-bg-subtle)] p-4 text-xs text-text-muted leading-relaxed">
          No finalized mock examinations recorded for this subject yet.
          {ms.active_attempts > 0 && " An active mock attempt is currently in progress."}
        </div>
      ) : (
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3.5">
              <p className="text-[11px] font-medium text-text-muted">Latest Total Marks</p>
              <p className="mt-1 font-display text-lg font-bold tabular-nums text-text-primary">
                {ms.latest_total_earned_marks !== null && ms.latest_maximum_marks !== null
                  ? `${ms.latest_total_earned_marks} / ${ms.latest_maximum_marks}`
                  : "Unavailable"}
              </p>
              <p className="text-xs font-mono text-accent-text tabular-nums">
                {fmtVal(ms.latest_marks_percent, "%")}
              </p>
            </div>

            <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3.5">
              <p className="text-[11px] font-medium text-text-muted">Objective Accuracy</p>
              <p className="mt-1 font-display text-lg font-bold tabular-nums text-text-primary">
                {fmtVal(ms.latest_objective_accuracy_percent, "%")}
              </p>
              <p className="text-xs text-text-muted tabular-nums">
                {ms.latest_objective_wrong ?? 0} wrong &middot; {ms.latest_blank_objective ?? 0} blank
              </p>
            </div>

            <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3.5">
              <p className="text-[11px] font-medium text-text-muted">Attempt Rate &amp; Penalty</p>
              <p className="mt-1 font-display text-lg font-bold tabular-nums text-text-primary">
                {fmtVal(ms.latest_attempt_rate_percent, "%")}
              </p>
              <p className="text-xs text-rose-600 dark:text-rose-400 tabular-nums">
                Negative deducted: {fmtVal(ms.latest_negative_deducted)}
              </p>
            </div>

            <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3.5">
              <p className="text-[11px] font-medium text-text-muted">
                Descriptive (Estimated offline)
              </p>
              <p className="mt-1 font-display text-lg font-bold tabular-nums text-text-primary">
                {ms.latest_descriptive_max_marks > 0 && ms.latest_estimated_descriptive_marks !== null
                  ? `${ms.latest_estimated_descriptive_marks} / ${ms.latest_descriptive_max_marks}`
                  : "None"}
              </p>
              <p className="text-xs text-text-muted">
                {ms.pending_descriptive_reviews > 0
                  ? `${ms.pending_descriptive_reviews} pending self-review`
                  : `${ms.finalized_attempts} finalized ${ms.finalized_attempts === 1 ? "attempt" : "attempts"}`}
              </p>
            </div>
          </div>
        </div>
      )}
    </BlueprintPanel>
  );
}
