import { useCallback, useEffect, useState } from "react";
import {
  addPrerequisite,
  deletePrerequisite,
  getWeaknessAnalysis,
} from "../../api/weakness";

const STATUS_STYLES = {
  weak: "border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 text-rose-800 dark:text-rose-300",
  developing: "border-amber-300 dark:border-amber-500/35 bg-amber-100 dark:bg-amber-100 dark:bg-amber-500/15 text-amber-800 dark:text-amber-300",
  strong: "border-emerald-300 dark:border-emerald-500/30 bg-emerald-100 dark:bg-emerald-100 dark:bg-emerald-500/15 text-emerald-800 dark:text-emerald-300",
  untested: "border-border-token bg-[var(--glass-bg-subtle)] text-text-muted",
};

export function WeaknessPanel({ subjectId, refreshKey, onSelectPracticeTopic }) {
  const [report, setReport] = useState(null);
  const [prereqTopic, setPrereqTopic] = useState("");
  const [targetTopic, setTargetTopic] = useState("");
  const [error, setError] = useState("");

  const fetchReport = useCallback(async () => {
    if (!subjectId) return;
    try {
      const data = await getWeaknessAnalysis(subjectId);
      setReport(data);
    } catch {
      setReport(null);
    }
  }, [subjectId]);

  useEffect(() => {
    fetchReport();
  }, [fetchReport, refreshKey]);

  const handleAddPrereq = async (e) => {
    e.preventDefault();
    if (!prereqTopic.trim() || !targetTopic.trim()) return;
    setError("");
    try {
      await addPrerequisite({
        subjectId,
        prerequisiteTopic: prereqTopic.trim(),
        topicName: targetTopic.trim(),
      });
      setPrereqTopic("");
      setTargetTopic("");
      await fetchReport();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add prerequisite.");
    }
  };

  if (!subjectId || !report) return null;

  return (
    <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl space-y-5">
      <div>
        <h3 className="text-base font-semibold text-text-primary">
          Adaptive Weakness Detection &amp; Concept Prerequisites
        </h3>
        <p className="mt-1 text-xs text-text-muted">
          Distinguishes untested topics from weak topics using actual quiz
          results and traces prerequisite dependencies.
        </p>
      </div>

      {report.diagnostic_recommendations?.length > 0 && (
        <div className="space-y-2.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-rose-800 dark:text-rose-300">
            Diagnostic Recommendations
          </h4>
          {report.diagnostic_recommendations.map((rec) => (
            <div
              key={rec.weak_topic}
              className="rounded-xl border border-rose-300 dark:border-rose-500/35 bg-rose-500/5 p-4 space-y-2"
            >
              <p className="text-xs text-text-primary">{rec.recommendation}</p>
              <div className="flex flex-wrap gap-2">
                {rec.prerequisite_checks.map((p) => (
                  <button
                    key={p.topic_name}
                    type="button"
                    onClick={() =>
                      onSelectPracticeTopic?.(
                        p.topic_name,
                        p.recommended_difficulty
                      )
                    }
                    className="rounded-md border border-indigo-300 dark:border-indigo-500/40 bg-indigo-100 dark:bg-indigo-500/15 px-2.5 py-1 text-xs font-medium text-indigo-800 dark:text-indigo-200 hover:bg-indigo-500/25 cursor-pointer"
                  >
                    Diagnose {p.topic_name} ({p.status} · {p.recommended_difficulty})
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {report.topics?.length > 0 && (
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          {report.topics.map((t) => (
            <div
              key={t.topic_name}
              className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3.5 flex flex-col justify-between gap-2"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="text-xs font-semibold text-text-primary">
                  {t.topic_name}
                </span>
                <span
                  className={`rounded border px-1.5 py-0.5 text-[10px] font-medium capitalize ${
                    STATUS_STYLES[t.status] || ""
                  }`}
                >
                  {t.status}
                </span>
              </div>
              <div className="flex items-center justify-between text-[11px] text-text-muted">
                <span>
                  {t.accuracy_percent !== null
                    ? `${t.accuracy_percent}% (${t.attempts} attempts)`
                    : "Not tested yet"}
                </span>
                <button
                  type="button"
                  onClick={() =>
                    onSelectPracticeTopic?.(
                      t.topic_name,
                      t.recommended_difficulty
                    )
                  }
                  className="text-indigo-700 dark:text-indigo-700 dark:text-indigo-300 hover:text-indigo-700 dark:text-indigo-300 cursor-pointer"
                >
                  Practice ({t.recommended_difficulty})
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="border-t border-border-token pt-4 space-y-3">
        <h4 className="text-xs font-semibold uppercase tracking-wider text-text-muted">
          Concept Prerequisite Links
        </h4>
        {error && (
          <p role="alert" className="text-xs text-rose-400">
            {error}
          </p>
        )}
        <form onSubmit={handleAddPrereq} className="flex flex-col gap-2 sm:flex-row">
          <input
            type="text"
            placeholder="Prerequisite (e.g. Functional Dependency)"
            value={prereqTopic}
            onChange={(e) => setPrereqTopic(e.target.value)}
            className="flex-1 rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-1.5 text-xs text-white"
          />
          <span className="self-center text-xs text-text-muted">&rarr;</span>
          <input
            type="text"
            placeholder="Target Topic (e.g. BCNF)"
            value={targetTopic}
            onChange={(e) => setTargetTopic(e.target.value)}
            className="flex-1 rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-1.5 text-xs text-white"
          />
          <button
            type="submit"
            className="rounded-lg border border-indigo-300 dark:border-indigo-500/40 bg-indigo-100 dark:bg-indigo-500/15 px-3 py-1.5 text-xs font-medium text-indigo-800 dark:text-indigo-200 hover:bg-indigo-500/25 cursor-pointer"
          >
            Add Link
          </button>
        </form>

        {report.prerequisites?.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {report.prerequisites.map((p) => (
              <span
                key={p.id}
                className="inline-flex items-center gap-1.5 rounded-md border border-border-token bg-[var(--glass-bg-subtle)] px-2.5 py-1 text-xs text-text-muted"
              >
                <span>
                  {p.prerequisite_topic} &rarr; {p.topic_name}
                </span>
                <button
                  type="button"
                  onClick={async () => {
                    await deletePrerequisite(p.id);
                    fetchReport();
                  }}
                  aria-label="Remove prerequisite"
                  className="text-rose-400 hover:text-rose-800 dark:text-rose-300 cursor-pointer"
                >
                  &times;
                </button>
              </span>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
