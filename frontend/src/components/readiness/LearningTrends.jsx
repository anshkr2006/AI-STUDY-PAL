import { Minus, TrendingDown, TrendingUp } from "lucide-react";
import { BlueprintPanel } from "../blueprint/BlueprintPrimitives";

function TrendBadge({ status }) {
  if (status === "improving") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
        <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />
        Improving
      </span>
    );
  }
  if (status === "declining") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/15 px-2.5 py-0.5 text-xs font-semibold text-rose-700 dark:text-rose-300">
        <TrendingDown className="h-3.5 w-3.5" aria-hidden="true" />
        Declining
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-slate-500/15 px-2.5 py-0.5 text-xs font-semibold text-text-muted">
      <Minus className="h-3.5 w-3.5" aria-hidden="true" />
      Stable
    </span>
  );
}

function formatShortDate(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
  } catch {
    return "";
  }
}

export function LearningTrends({ trends }) {
  const topicTrends = trends?.topic_trends || [];
  const overall = trends?.overall_status || "insufficient_data";

  return (
    <BlueprintPanel className="p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-display text-base font-bold text-text-primary">
            Performance Trends
          </h3>
          <p className="text-xs text-text-muted">
            See how your performance changes over time.
          </p>
        </div>
        {topicTrends.length > 0 && <TrendBadge status={overall} />}
      </div>

      {topicTrends.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border-token bg-[var(--glass-bg-subtle)] p-4 text-xs text-text-muted leading-relaxed space-y-2">
          <p>Complete more quizzes on this topic to see your progress.</p>
          <details className="text-[11px]">
            <summary className="cursor-pointer font-semibold text-text-secondary hover:text-text-primary">
              Eligibility details
            </summary>
            <p className="mt-1.5 text-text-muted">
              Trends compare at least two non-overlapping quiz batches on the same topic and difficulty, with 2 or more answered questions in each batch.
            </p>
          </details>
        </div>
      ) : (
        <div className="space-y-3">
          {topicTrends.map((tr) => {
            const deltaSign = tr.delta_percent > 0 ? "+" : "";
            const isSmallSample = (tr.earlier_total || 0) < 3 || (tr.recent_total || 0) < 3;
            const startLabel = formatShortDate(tr.date_range?.start);
            const endLabel = formatShortDate(tr.date_range?.end);

            return (
              <div
                key={`${tr.canonical_topic}-${tr.difficulty}`}
                className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-text-primary truncate">
                      {tr.canonical_topic}
                    </p>
                    <p className="text-[11px] text-text-muted capitalize">
                      {tr.difficulty} quizzes
                      {startLabel && endLabel ? ` · ${startLabel} to ${endLabel}` : ""}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="font-mono text-xs font-semibold tabular-nums text-text-primary">
                      {deltaSign}
                      {tr.delta_percent} percentage points
                    </span>
                    <TrendBadge status={tr.status} />
                  </div>
                </div>

                {/* Paired comparison bars (no fabricated continuous line) */}
                <div className="grid gap-2 sm:grid-cols-2">
                  <div className="space-y-1">
                    <div className="flex justify-between text-xs text-text-muted">
                      <span>Earlier ({tr.earlier_correct}/{tr.earlier_total})</span>
                      <span className="font-mono font-semibold text-text-primary tabular-nums">
                        {tr.earlier_percent}%
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--surface)] border border-border-token">
                      <div
                        className="h-full rounded-full bg-slate-400 dark:bg-slate-500"
                        style={{ width: `${Math.max(0, Math.min(100, tr.earlier_percent))}%` }}
                      />
                    </div>
                  </div>
                  <div className="space-y-1">
                    <div className="flex justify-between text-xs text-text-muted">
                      <span>Recent ({tr.recent_correct}/{tr.recent_total})</span>
                      <span className="font-mono font-semibold text-accent-text tabular-nums">
                        {tr.recent_percent}%
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--surface)] border border-border-token">
                      <div
                        className="h-full rounded-full bg-accent"
                        style={{ width: `${Math.max(0, Math.min(100, tr.recent_percent))}%` }}
                      />
                    </div>
                  </div>
                </div>

                {isSmallSample && (
                  <p className="text-[11px] text-text-muted">
                    Limited sample size ({tr.earlier_total} earlier, {tr.recent_total} recent answered questions) — interpret cautiously.
                  </p>
                )}
              </div>
            );
          })}
          {trends?.heuristic_note && (
            <p className="text-[11px] text-text-muted leading-relaxed">
              {trends.heuristic_note}
            </p>
          )}
        </div>
      )}
    </BlueprintPanel>
  );
}
