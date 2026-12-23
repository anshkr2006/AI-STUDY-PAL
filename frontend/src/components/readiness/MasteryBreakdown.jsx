import { m, useReducedMotion } from "framer-motion";

const CATEGORIES = [
  {
    key: "strong",
    label: "Strong",
    barClass: "bg-emerald-500 dark:bg-emerald-400",
    dotClass: "bg-emerald-500 dark:bg-emerald-400",
    textClass: "text-white dark:text-slate-950",
  },
  {
    key: "developing",
    label: "Developing",
    barClass: "bg-amber-500 dark:bg-amber-400",
    dotClass: "bg-amber-500 dark:bg-amber-400",
    textClass: "text-slate-950",
  },
  {
    key: "weak",
    label: "Weak",
    barClass: "bg-rose-500 dark:bg-rose-400",
    dotClass: "bg-rose-500 dark:bg-rose-400",
    textClass: "text-white dark:text-slate-950",
  },
  {
    key: "unassessed",
    label: "Unassessed",
    barClass: "bg-slate-400 dark:bg-slate-500",
    dotClass: "bg-slate-400 dark:bg-slate-500",
    textClass: "text-white",
  },
];

/**
 * Derive syllabus-scoped mastery counts strictly from `in_syllabus` topics so:
 * - strong + developing + weak + unassessed === syllabusTopics.length
 * - blank-only topics remain Unassessed (never Weak)
 * - uncorroborated repeated-only Strong topics are grouped under Developing
 */
export function computeSyllabusDistribution(topics = []) {
  const counts = { strong: 0, developing: 0, weak: 0, unassessed: 0 };
  let uncorroboratedStrong = 0;

  for (const t of topics) {
    if (!t.in_syllabus) continue;
    if (t.answered_count === 0 || t.mastery_status === "untested") {
      counts.unassessed += 1;
    } else if (t.mastery_status === "strong") {
      if (t.mastery_supported_by_distinct_evidence === false) {
        counts.developing += 1;
        uncorroboratedStrong += 1;
      } else {
        counts.strong += 1;
      }
    } else if (t.mastery_status === "weak") {
      counts.weak += 1;
    } else {
      counts.developing += 1;
    }
  }

  return {
    ...counts,
    total: counts.strong + counts.developing + counts.weak + counts.unassessed,
    uncorroboratedStrong,
  };
}

export function MasteryBreakdown({
  topics = [],
  totalSyllabusTopics = 0,
  activeFilter = "all",
  onSelectFilter,
}) {
  const prefersReducedMotion = useReducedMotion();
  const dist = computeSyllabusDistribution(topics);
  const denom = dist.total > 0 ? dist.total : totalSyllabusTopics;

  const handleToggle = (key) => {
    if (typeof onSelectFilter !== "function") return;
    onSelectFilter(activeFilter === key ? "all" : key);
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-display text-lg font-bold text-text-primary">
          Mastery breakdown
        </h2>
        {activeFilter !== "all" && (
          <button
            type="button"
            onClick={() => onSelectFilter("all")}
            className="text-xs font-semibold text-accent-text hover:underline cursor-pointer"
          >
            Clear filter
          </button>
        )}
      </div>

      {/* Horizontal segmented progress bar */}
      <div
        className="flex h-7 w-full overflow-hidden rounded-full border border-border-token bg-[var(--glass-bg-subtle)]"
        role="group"
        aria-label="Syllabus topic mastery distribution"
      >
        {denom > 0 ? (
          CATEGORIES.map((cat) => {
            const count = dist[cat.key];
            if (count <= 0) return null;
            const pct = (count / denom) * 100;
            const isSelected = activeFilter === cat.key;
            return (
              <m.button
                key={cat.key}
                type="button"
                onClick={() => handleToggle(cat.key)}
                title={`${cat.label}: ${count} ${count === 1 ? "topic" : "topics"}`}
                aria-label={`Filter by ${cat.label}: ${count} ${count === 1 ? "topic" : "topics"}`}
                aria-pressed={isSelected}
                initial={prefersReducedMotion ? false : { opacity: 0.6 }}
                animate={{ opacity: activeFilter === "all" || isSelected ? 1 : 0.45 }}
                transition={{ duration: 0.2 }}
                style={{ width: `${pct}%` }}
                className={`${cat.barClass} flex items-center justify-center text-xs font-bold tabular-nums transition-opacity focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent cursor-pointer ${cat.textClass}`}
              >
                {pct >= 9 ? count : null}
              </m.button>
            );
          })
        ) : (
          <div className="flex w-full items-center justify-center text-xs text-text-muted">
            No syllabus topics to distribute
          </div>
        )}
      </div>

      {/* Four labelled rows */}
      <div className="divide-y divide-border-token rounded-xl border border-border-token bg-[var(--glass-bg-subtle)]">
        {CATEGORIES.map((cat) => {
          const count = dist[cat.key];
          const isSelected = activeFilter === cat.key;
          return (
            <button
              key={cat.key}
              type="button"
              onClick={() => handleToggle(cat.key)}
              aria-pressed={isSelected}
              className={`flex w-full items-center justify-between px-4 py-2.5 text-sm transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent first:rounded-t-xl last:rounded-b-xl ${
                isSelected
                  ? "bg-accent-soft text-accent-text font-semibold"
                  : "text-text-primary hover:bg-[var(--glass-bg)]"
              }`}
            >
              <span className="flex items-center gap-2.5">
                <span
                  aria-hidden="true"
                  className={`h-2.5 w-2.5 rounded-full ${cat.dotClass}`}
                />
                <span>{cat.label}</span>
              </span>
              <span className="font-mono text-xs font-semibold tabular-nums text-text-muted">
                {count} {count === 1 ? "topic" : "topics"}
              </span>
            </button>
          );
        })}
      </div>

      {dist.uncorroboratedStrong > 0 && (
        <p className="text-xs text-text-muted leading-relaxed">
          {dist.uncorroboratedStrong}{" "}
          {dist.uncorroboratedStrong === 1 ? "topic has" : "topics have"} high historical
          accuracy from repeated questions only and{" "}
          {dist.uncorroboratedStrong === 1 ? "is" : "are"} grouped under Developing until
          verified across 3+ distinct questions.
        </p>
      )}
    </div>
  );
}
