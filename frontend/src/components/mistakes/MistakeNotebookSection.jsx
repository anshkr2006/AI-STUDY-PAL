import {
  BookOpenCheck,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Layers,
  RefreshCw,
  RotateCcw,
  Search,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  addMistakeToFlashcards,
  getMistakeDetail,
  listMistakes,
  reopenMistake,
  startMistakeRetry,
  submitMistakeRetry,
} from "../../api/mistakes";
import { listSubjects } from "../../api/subjects";
import {
  BlueprintButton,
  BlueprintEmptyState,
  BlueprintPageHeader,
  BlueprintPanel,
  BlueprintStat,
} from "../blueprint/BlueprintPrimitives";
import { Skeleton } from "../ui";

const STATUS_META = {
  unresolved: {
    label: "Unresolved",
    cls: "border-rose-500/30 bg-rose-500/10 text-rose-800 dark:text-rose-200",
  },
  improving: {
    label: "Improving",
    cls: "border-amber-500/30 bg-amber-500/12 text-amber-800 dark:text-amber-200",
  },
  resolved: {
    label: "Resolved",
    cls: "border-emerald-500/30 bg-emerald-500/12 text-emerald-800 dark:text-emerald-200",
  },
};

export function MistakeNotebookSection() {
  const navigate = useNavigate();
  const [mistakes, setMistakes] = useState([]);
  const [summary, setSummary] = useState({
    total_unique_mistakes: 0,
    total_occurrences: 0,
    unresolved_count: 0,
    improving_count: 0,
    resolved_count: 0,
    repeated_count: 0,
  });
  const [subjects, setSubjects] = useState([]);

  const [search, setSearch] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [repeatedOnly, setRepeatedOnly] = useState(false);
  const [sort, setSort] = useState("recent");

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState(null);

  const [expandedId, setExpandedId] = useState(null);
  const [occurrencesMap, setOccurrencesMap] = useState({});
  const [retryState, setRetryState] = useState(null); // {session_id, mistake_id, question_text, options, selectedSlot, result}
  const [busyId, setBusyId] = useState(null);

  const fetchAll = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [mRes, sRes] = await Promise.all([
        listMistakes({
          subjectId: subjectFilter,
          status: statusFilter,
          repeated: repeatedOnly,
          search,
          sort,
        }),
        listSubjects(),
      ]);
      setMistakes(mRes.mistakes || []);
      if (mRes.summary) setSummary(mRes.summary);
      setSubjects(sRes.subjects || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load Mistake Notebook.");
    } finally {
      setIsLoading(false);
    }
  }, [subjectFilter, statusFilter, repeatedOnly, search, sort]);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  const handleToggleExpand = async (mistakeId) => {
    if (expandedId === mistakeId) {
      setExpandedId(null);
      return;
    }
    setExpandedId(mistakeId);
    try {
      const res = await getMistakeDetail(mistakeId);
      setOccurrencesMap((prev) => ({
        ...prev,
        [mistakeId]: res.mistake?.occurrences || [],
      }));
    } catch {
      // Non-blocking timeline load
    }
  };

  const handleStartRetry = async (mistakeId) => {
    setBusyId(mistakeId);
    setError("");
    setNotice(null);
    try {
      const res = await startMistakeRetry(mistakeId);
      setRetryState({ ...res.retry, selectedSlot: null, result: null });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start retry.");
    } finally {
      setBusyId(null);
    }
  };

  const handleSubmitRetry = async () => {
    if (!retryState || retryState.selectedSlot === null || retryState.result) return;
    setBusyId(retryState.mistake_id);
    setError("");
    try {
      const res = await submitMistakeRetry(retryState.session_id, retryState.selectedSlot);
      setRetryState((prev) => ({ ...prev, result: res.result }));
      if (res.summary) setSummary(res.summary);
      const updated = res.result?.mistake;
      if (updated) {
        setMistakes((prev) => prev.map((m) => (m.id === updated.id ? updated : m)));
        setOccurrencesMap((prev) => ({ ...prev, [updated.id]: updated.occurrences || [] }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit retry.");
    } finally {
      setBusyId(null);
    }
  };

  const handleAddFlashcard = async (mistakeId) => {
    setBusyId(mistakeId);
    setNotice(null);
    try {
      const res = await addMistakeToFlashcards(mistakeId);
      setNotice({ type: "success", text: res.message || "Added to Smart Revision." });
      setMistakes((prev) =>
        prev.map((m) =>
          m.id === mistakeId ? { ...m, linked_revision_card_id: res.card?.id || m.linked_revision_card_id } : m
        )
      );
    } catch (err) {
      setNotice({ type: "error", text: err instanceof Error ? err.message : "Could not create flashcard." });
    } finally {
      setBusyId(null);
    }
  };

  const handleReopen = async (mistakeId) => {
    setBusyId(mistakeId);
    setNotice(null);
    try {
      const res = await reopenMistake(mistakeId);
      if (res.summary) setSummary(res.summary);
      if (res.mistake) {
        setMistakes((prev) => prev.map((m) => (m.id === mistakeId ? res.mistake : m)));
        setOccurrencesMap((prev) => ({ ...prev, [mistakeId]: res.mistake.occurrences || [] }));
      }
      setNotice({ type: "success", text: "Mistake reopened for additional practice." });
    } catch (err) {
      setNotice({ type: "error", text: err instanceof Error ? err.message : "Could not reopen mistake." });
    } finally {
      setBusyId(null);
    }
  };

  const hasFilters = Boolean(search.trim() || subjectFilter || statusFilter || repeatedOnly);
  const allResolved =
    summary.total_unique_mistakes > 0 &&
    summary.unresolved_count === 0 &&
    summary.improving_count === 0;

  return (
    <div className="space-y-6">
      <BlueprintPanel className="p-6">
        <BlueprintPageHeader
          eyebrow="Practice"
          title="Mistake Notebook"
          description="Learn from your mistakes and practise what needs another look."
          actions={
            <>
              {mistakes.some((m) => m.status !== "resolved") && (
                <BlueprintButton
                  variant="primary"
                  size="sm"
                  onClick={() => {
                    const target = mistakes.find((m) => m.status !== "resolved");
                    if (target) handleStartRetry(target.id);
                  }}
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Retry Mistakes
                </BlueprintButton>
              )}
              <BlueprintButton
                variant="secondary"
                size="sm"
                onClick={() => navigate("/dashboard/quizzes")}
              >
                Start Focused Practice
              </BlueprintButton>
            </>
          }
        />
      </BlueprintPanel>

      {/* Summary Metrics */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        <BlueprintStat
          label="Unique Mistakes"
          value={summary.total_unique_mistakes}
          sublabel={`${summary.total_occurrences} total occurrences`}
        />
        <BlueprintStat
          label="Unresolved"
          value={summary.unresolved_count}
          sublabel="Need retry practice"
          tone="orange"
        />
        <BlueprintStat
          label="Improving"
          value={summary.improving_count}
          sublabel="1 correct retry done"
          tone="primary"
        />
        <BlueprintStat
          label="Resolved"
          value={summary.resolved_count}
          sublabel="2 consecutive correct"
          tone="success"
        />
        <BlueprintStat
          label="Repeated"
          value={summary.repeated_count}
          sublabel="Missed 2+ times"
        />
      </div>

      {/* Active Retry Panel (server-controlled, answer hidden until submit) */}
      {retryState && (
        <BlueprintPanel cobalt className="p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-white/80">
                Retry Session · {retryState.subject_name} · {retryState.canonical_topic}
              </p>
              <h3 className="mt-1 font-display text-lg font-bold text-white">
                {retryState.question_text}
              </h3>
            </div>
            <button
              type="button"
              onClick={() => setRetryState(null)}
              className="rounded-full border border-white/30 bg-white/15 px-3 py-1 text-xs font-semibold text-white hover:bg-white/25 cursor-pointer"
            >
              Close
            </button>
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            {retryState.options.map((opt, slot) => {
              const selected = retryState.selectedSlot === slot;
              const isCorrectSlot = retryState.result && retryState.result.correct_slot === slot;
              const isWrongPicked =
                retryState.result &&
                !retryState.result.is_correct &&
                retryState.result.selected_slot === slot;
              let cls = "border-white/25 bg-white/10 text-white hover:bg-white/20";
              if (isCorrectSlot) {
                cls = "border-emerald-300 bg-emerald-500 text-white font-semibold";
              } else if (isWrongPicked) {
                cls = "border-rose-300 bg-rose-500 text-white font-semibold";
              } else if (selected) {
                cls = "border-white bg-white text-[#073DF3] font-semibold";
              }
              return (
                <button
                  key={slot}
                  type="button"
                  disabled={Boolean(retryState.result)}
                  onClick={() => setRetryState((prev) => ({ ...prev, selectedSlot: slot }))}
                  className={`rounded-xl border px-4 py-2.5 text-left text-sm transition cursor-pointer disabled:cursor-default ${cls}`}
                >
                  {opt}
                </button>
              );
            })}
          </div>

          {!retryState.result ? (
            <button
              type="button"
              disabled={retryState.selectedSlot === null || busyId === retryState.mistake_id}
              onClick={handleSubmitRetry}
              className="rounded-full bg-white px-5 py-2 text-sm font-semibold text-[#073DF3] shadow-lg hover:bg-[#eef2ff] disabled:opacity-50 cursor-pointer"
            >
              {busyId === retryState.mistake_id ? "Checking..." : "Submit Retry"}
            </button>
          ) : (
            <div className="rounded-xl border border-white/30 bg-white/12 p-4 text-sm text-white space-y-1.5">
              <p className="font-semibold">
                {retryState.result.is_correct
                  ? `Correct! Status updated to ${STATUS_META[retryState.result.mistake.status]?.label || retryState.result.mistake.status}.`
                  : `Incorrect. Correct answer: ${retryState.result.correct_answer_text}. Status reopened as Unresolved.`}
              </p>
              {retryState.result.explanation && (
                <p className="text-xs text-white/90">{retryState.result.explanation}</p>
              )}
              {retryState.result.source_reference && (
                <p className="text-[11px] font-mono text-white/80">
                  Source: {retryState.result.source_reference.document_title} (p.{" "}
                  {retryState.result.source_reference.page_number})
                </p>
              )}
            </div>
          )}
        </BlueprintPanel>
      )}

      {/* Filters */}
      <BlueprintPanel className="p-4 sm:p-5">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted" aria-hidden="true" />
            <input
              type="search"
              aria-label="Search mistakes"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search question, topic, or explanation..."
              className="glass-input w-full rounded-xl py-2 pl-9 pr-3 text-sm"
            />
          </div>

          <select
            aria-label="Filter mistakes by subject"
            value={subjectFilter}
            onChange={(e) => setSubjectFilter(e.target.value)}
            className="glass-input rounded-xl px-3 py-2 text-sm"
          >
            <option value="">All Subjects</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter mistakes by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="glass-input rounded-xl px-3 py-2 text-sm"
          >
            <option value="">All Statuses</option>
            <option value="unresolved">Unresolved</option>
            <option value="improving">Improving</option>
            <option value="resolved">Resolved</option>
          </select>

          <select
            aria-label="Sort mistakes"
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            className="glass-input rounded-xl px-3 py-2 text-sm"
          >
            <option value="recent">Most Recent</option>
            <option value="frequent">Most Frequent</option>
          </select>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
          <label className="inline-flex items-center gap-2 text-text-muted cursor-pointer">
            <input
              type="checkbox"
              checked={repeatedOnly}
              onChange={(e) => setRepeatedOnly(e.target.checked)}
              className="accent-[#073DF3]"
            />
            <span>Repeated mistakes only (2+ times)</span>
          </label>
          {hasFilters && (
            <button
              type="button"
              onClick={() => {
                setSearch("");
                setSubjectFilter("");
                setStatusFilter("");
                setRepeatedOnly(false);
              }}
              className="font-semibold text-accent-text hover:underline cursor-pointer"
            >
              Clear filters
            </button>
          )}
        </div>
      </BlueprintPanel>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-sm font-medium text-rose-800 dark:text-rose-200">
          {error}
        </div>
      )}
      {notice && (
        <div
          role={notice.type === "error" ? "alert" : "status"}
          className={`rounded-xl border px-4 py-3 text-sm font-medium ${
            notice.type === "error"
              ? "border-rose-500/35 bg-rose-500/10 text-rose-800 dark:text-rose-200"
              : "border-emerald-500/30 bg-emerald-500/12 text-emerald-800 dark:text-emerald-200"
          }`}
        >
          {notice.text}
        </div>
      )}

      {/* List / Empty States */}
      {isLoading ? (
        <div className="space-y-3" aria-busy="true">
          <Skeleton className="h-28 w-full rounded-2xl" />
          <Skeleton className="h-28 w-full rounded-2xl" />
        </div>
      ) : mistakes.length === 0 ? (
        <BlueprintPanel className="p-6">
          {allResolved && !hasFilters ? (
            <BlueprintEmptyState
              icon={<CheckCircle2 className="h-5 w-5" aria-hidden="true" />}
              title="All recorded mistakes are resolved"
              description="Every tracked mistake met the 2-consecutive-correct retry criterion. Keep practicing new topics to stay sharp."
              actionLabel="Start a Quiz"
              onAction={() => navigate("/dashboard/quizzes")}
            />
          ) : (
            <BlueprintEmptyState
              icon={<BookOpenCheck className="h-5 w-5" aria-hidden="true" />}
              title={hasFilters ? "No mistakes match your filters" : "Your mistake notebook is empty."}
              description={
                hasFilters
                  ? "Adjust your search or status filter to inspect other recorded mistakes."
                  : "Incorrect or skipped quiz answers are saved here automatically so you can retry and master them."
              }
              actionLabel="Start a Quiz"
              onAction={() => navigate("/dashboard/quizzes")}
            />
          )}
        </BlueprintPanel>
      ) : (
        <div className="space-y-3">
          {mistakes.map((m) => {
            const meta = STATUS_META[m.status] || STATUS_META.unresolved;
            const expanded = expandedId === m.id;
            const timeline = occurrencesMap[m.id] || [];
            return (
              <BlueprintPanel key={m.id} className="p-5 space-y-3">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2 text-[11px]">
                      <span className={`rounded-full border px-2.5 py-0.5 font-semibold ${meta.cls}`}>
                        {meta.label}
                      </span>
                      <span className="font-semibold text-accent-text">{m.subject_name}</span>
                      <span className="text-text-muted">&middot; {m.canonical_topic}</span>
                      <span className="rounded-full border border-border-token bg-[var(--glass-bg-subtle)] px-2 py-0.5 font-mono text-text-muted">
                        Missed {m.mistake_count}×
                      </span>
                    </div>
                    <p className="text-sm font-semibold text-text-primary leading-snug">
                      {m.question_text}
                    </p>
                    <p className="text-xs text-text-muted">
                      Last attempted: {new Date(m.last_incorrect_at).toLocaleDateString()} &middot; Consecutive correct retries: {m.consecutive_correct_retries}/2
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <BlueprintButton
                      variant="primary"
                      size="sm"
                      disabled={busyId === m.id}
                      onClick={() => handleStartRetry(m.id)}
                    >
                      <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                      Retry
                    </BlueprintButton>
                    <button
                      type="button"
                      onClick={() => handleToggleExpand(m.id)}
                      aria-expanded={expanded}
                      className="inline-flex items-center gap-1 rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-1.5 text-xs font-medium text-text-primary hover:border-accent cursor-pointer"
                    >
                      <span>{expanded ? "Hide" : "Details"}</span>
                      {expanded ? (
                        <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : (
                        <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                    </button>
                  </div>
                </div>

                {expanded && (
                  <div className="border-t border-border-token pt-4 space-y-3 text-xs">
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <div className="rounded-xl border border-rose-500/25 bg-rose-500/10 p-3">
                        <p className="font-semibold text-rose-800 dark:text-rose-200">Your Last Answer</p>
                        <p className="mt-1 text-text-primary">
                          {m.last_selected_text || "Skipped (no answer selected)"}
                        </p>
                      </div>
                      <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/10 p-3">
                        <p className="font-semibold text-emerald-800 dark:text-emerald-200">Correct Answer</p>
                        <p className="mt-1 text-text-primary">{m.correct_answer_text}</p>
                      </div>
                    </div>

                    {m.explanation && (
                      <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3">
                        <p className="font-semibold text-text-primary">Explanation</p>
                        <p className="mt-1 text-text-muted leading-relaxed">{m.explanation}</p>
                      </div>
                    )}

                    {m.source_reference && (
                      <p className="font-mono text-[11px] text-accent-text">
                        Source: {m.source_reference.document_title} (p. {m.source_reference.page_number})
                      </p>
                    )}

                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <BlueprintButton
                        variant="secondary"
                        size="sm"
                        disabled={busyId === m.id}
                        onClick={() => handleAddFlashcard(m.id)}
                      >
                        <Layers className="h-3.5 w-3.5" aria-hidden="true" />
                        {m.linked_revision_card_id ? "View / Linked in Smart Revision" : "Add to Smart Revision"}
                      </BlueprintButton>
                      {m.status === "resolved" && (
                        <BlueprintButton
                          variant="ghost"
                          size="sm"
                          disabled={busyId === m.id}
                          onClick={() => handleReopen(m.id)}
                        >
                          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                          Reopen
                        </BlueprintButton>
                      )}
                    </div>

                    {timeline.length > 0 && (
                      <div className="pt-2">
                        <p className="font-semibold text-text-primary mb-1.5">Attempt Timeline</p>
                        <ul className="space-y-1 text-[11px] text-text-muted">
                          {timeline.slice(0, 6).map((occ) => (
                            <li key={occ.id} className="flex items-center justify-between gap-2">
                              <span className="capitalize">
                                {occ.occurrence_type.replaceAll("_", " ")}
                                {occ.selected_text ? ` — ${occ.selected_text}` : ""}
                              </span>
                              <span className="font-mono shrink-0">
                                {new Date(occ.created_at).toLocaleDateString()}
                              </span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                )}
              </BlueprintPanel>
            );
          })}
        </div>
      )}
    </div>
  );
}
