import { AlertTriangle, CheckCircle2, Info } from "lucide-react";
import { BlueprintPanel } from "../blueprint/BlueprintPrimitives";

function InsightIcon({ severity }) {
  if (severity === "positive") {
    return (
      <CheckCircle2
        className="h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400 mt-0.5"
        aria-hidden="true"
      />
    );
  }
  if (severity === "attention") {
    return (
      <AlertTriangle
        className="h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400 mt-0.5"
        aria-hidden="true"
      />
    );
  }
  return (
    <Info
      className="h-4 w-4 shrink-0 text-accent-text mt-0.5"
      aria-hidden="true"
    />
  );
}

export function LearningInsights({ insights = [] }) {
  const visible = Array.isArray(insights) ? insights.slice(0, 5) : [];

  return (
    <BlueprintPanel className="p-6 space-y-4">
      <div>
        <h3 className="font-display text-base font-bold text-text-primary">
          Personalized Learning Insights
        </h3>
        <p className="text-xs text-text-muted">
          See what&rsquo;s improving and where you need more practice.
        </p>
      </div>

      {visible.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border-token bg-[var(--glass-bg-subtle)] p-4 text-xs text-text-muted">
          Complete a quiz or analyze your syllabus to generate learning insights.
        </div>
      ) : (
        <ul className="space-y-2.5" aria-label="Personalized learning insights">
          {visible.map((item) => (
            <li
              key={item.id}
              className="flex items-start gap-3 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3.5"
            >
              <InsightIcon severity={item.severity} />
              <div className="min-w-0 space-y-0.5">
                <p className="text-sm font-semibold text-text-primary leading-snug">
                  {item.title}
                </p>
                <p className="text-xs text-text-muted leading-relaxed break-words">
                  {item.message}
                </p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </BlueprintPanel>
  );
}
