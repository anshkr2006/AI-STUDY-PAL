import {
  BookOpenCheck,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Layers,
  RefreshCw,
  RotateCcw,
  Search,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  addMistakeToFlashcards,
  getMistakeDetail,
  listMistakes,
  reopenMistake,
  startBatchMistakeRetry,
  startMistakeRetry,
  submitMistakeRetry,
} from "../../api/mistakes";
import { listSubjects } from "../../api/subjects";
import { useRouteContextParams } from "../../hooks/useRouteContextParams";
import {
  BlueprintButton,
  BlueprintEmptyState,
  BlueprintPageHeader,
  BlueprintPanel,
  BlueprintStat,
} from "../blueprint/BlueprintPrimitives";
import { Skeleton } from "../ui";

const PER_PAGE = 10;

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
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [topics, setTopics] = useState([]);
  const [summary, setSummary] = useState({
    total_unique_mistakes: 0,
    total_occurrences: 0,
    unresolved_count: 0,
    improving_count: 0,
    resolved_count: 0,
    repeated_count: 0,
  });
  const [subjects, setSubjects] = useState([]);
  const [subjectsReady, setSubjectsReady] = useState(false);

  const [search, setSearch] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [topicFilter, setTopicFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const { rawSubjectId } = useRouteContextParams({
    subjects,
    onApplySubject: useCallback((id) => {
      setSubjectFilter(id);
      setPage(1);
    }, []),
    onApplyTopic: useCallback((t) => {
      setTopicFilter(t);
      setPage(1);
    }, []),
  });
  const [repeatedOnly, setRepeatedOnly] = useState(false);
  const [sort, setSort] = useState("recent");

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState(null);

  const [expandedId, setExpandedId] = useState(null);
  const [occurrencesMap, setOccurrencesMap] = useState({});
  // Active retry queue (works seamlessly for both single and batch retry)
  const [retryQueue, setRetryQueue] = useState(null);
  // {sessions: [...], index: 0, selectedSlot: null, results: [], showSummary: false, isBatch: false}
  const [busyId, setBusyId] = useState(null);
  const [startingBatch, setStartingBatch] = useState(false);
  const retryPanelRef = useRef(null);
  const lastFocusedTriggerRef = useRef(null);
  const lastScrolledSessionKeyRef = useRef(null);
  const requestSeqRef = useRef(0);

  useEffect(() => {
    const key = retryQueue && !retryQueue.showSummary ? retryQueue.sessions[0]?.session_id : null;
    if (!key || lastScrolledSessionKeyRef.current === key) return;
    lastScrolledSessionKeyRef.current = key;
    const node = retryPanelRef.current;
    if (!node) return;
    const reduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    node.scrollIntoView?.({ behavior: reduced ? "auto" : "smooth", block: "start" });
    node.focus?.({ preventScroll: true });
  }, [retryQueue]);

  const closeRetry = useCallback(() => {
    setRetryQueue(null);
    lastScrolledSessionKeyRef.current = null;
    const trigger = lastFocusedTriggerRef.current;
    if (trigger && typeof trigger.focus === "function") {
      setTimeout(() => trigger.focus(), 0);
    }
  }, []);

  useEffect(() => {
    let active = true;
    listSubjects()
      .then((sRes) => {
        if (active) setSubjects(sRes.subjects || []);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setSubjectsReady(true);
      });
    return () => {
      active = false;
    };
  }, []);

  const fetchAll = useCallback(async () => {
    if (!subjectsReady) return;
    if (
      rawSubjectId &&
      subjects.some((s) => String(s.id) === rawSubjectId) &&
      subjectFilter !== rawSubjectId
    ) {
      return;
    }
    const seq = ++requestSeqRef.current;
    setIsLoading(true);
    setError("");
    try {
      const mRes = await listMistakes({
        subjectId: subjectFilter,
        topic: topicFilter,
        status: statusFilter,
        repeated: repeatedOnly,
        search,
        sort,
        page,
        perPage: PER_PAGE,
      });
      if (requestSeqRef.current !== seq) return;
      setMistakes(mRes.mistakes || []);
      setTotal(Number(mRes.total || 0));
      setTopics(Array.isArray(mRes.topics) ? mRes.topics : []);
      if (mRes.summary) setSummary(mRes.summary);
      setIsLoading(false);
    } catch (err) {
      if (requestSeqRef.current !== seq) return;
      setError(err instanceof Error ? err.message : "Failed to load Mistake Notebook.");
      setIsLoading(false);
    }
  }, [subjectsReady, subjects, rawSubjectId, subjectFilter, topicFilter, statusFilter, repeatedOnly, search, sort, page]);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  const handleFilterChange = (setter) => (value) => {
    setter(value);
    setPage(1);
  };

  const handleSubjectChange = (value) => {
    setSubjectFilter(value);
    setTopicFilter("");
    setPage(1);
  };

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

  const handleStartRetry = async (mistakeId, triggerEl = null) => {
    lastFocusedTriggerRef.current = triggerEl || document.activeElement;
    setBusyId(mistakeId);
    setError("");
    setNotice(null);
    try {
      const res = await startMistakeRetry(mistakeId);
      setRetryQueue({
        sessions: [res.retry],
        index: 0,
        selectedSlot: null,
        results: [],
        showSummary: false,
        isBatch: false,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start retry.");
    } finally {
      setBusyId(null);
    }
  };

  const handleStartBatchRetry = async (e) => {
    lastFocusedTriggerRef.current = e?.currentTarget || document.activeElement;
    setStartingBatch(true);
    setError("");
    setNotice(null);
    try {
      const res = await startBatchMistakeRetry({
        subjectId: subjectFilter,
        topic: topicFilter,
        status: statusFilter,
        repeatedOnly,
        limit: 10,
      });
      const sessions = res.sessions || [];
      if (sessions.length === 0) {
        setNotice({ type: "success", text: "No mistakes match your current filters for retry practice." });
        return;
      }
      setRetryQueue({
        sessions,
        index: 0,
        selectedSlot: null,
        results: [],
        showSummary: false,
        isBatch: sessions.length > 1,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start batch retry session.");
    } finally {
      setStartingBatch(false);
    }
  };

  const activeSession =
    retryQueue && !retryQueue.showSummary ? retryQueue.sessions[retryQueue.index] : null;
  const activeResult =
    retryQueue && !retryQueue.showSummary ? retryQueue.results[retryQueue.index] || null : null;

  const handleSubmitRetry = async () => {
    if (!activeSession || retryQueue.selectedSlot === null || activeResult) return;
    setBusyId(activeSession.mistake_id);
    setError("");
    try {
      const res = await submitMistakeRetry(activeSession.session_id, retryQueue.selectedSlot);
      if (res.summary) setSummary(res.summary);
      const updated = res.result?.mistake;
      if (updated) {
        setMistakes((prev) => prev.map((m) => (m.id === updated.id ? updated : m)));
        setOccurrencesMap((prev) => ({ ...prev, [updated.id]: updated.occurrences || [] }));
      }
      setRetryQueue((prev) => {
        if (!prev) return prev;
        const nextResults = [...prev.results];
        nextResults[prev.index] = res.result;
        return { ...prev, results: nextResults };
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit retry.");
    } finally {
      setBusyId(null);
    }
  };

  const handleAdvanceRetry = () => {
    setRetryQueue((prev) => {
      if (!prev) return prev;
      if (prev.index + 1 >= prev.sessions.length) {
        return { ...prev, showSummary: true, selectedSlot: null };
      }
      return { ...prev, index: prev.index + 1, selectedSlot: null };
    });
  };

  const handleAddFlashcard = async (mistakeId) => {
    setBusyId(mistakeId);
    setNotice(null);
    try {
      const res = await addMistakeToFlashcards(mistakeId);
      setNotice({ type: "success", text: res.message || "Added to Smart Revision." });
      setMistakes((prev) =>
        prev.map((m) =>
          m.id === mistakeId
            ? { ...m, linked_revision_card_id: res.card?.id || m.linked_revision_card_id }
            : m
        )
      );
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Could not create flashcard.",
      });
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
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Could not reopen mistake.",
      });
    } finally {
      setBusyId(null);
    }
  };

  const hasFilters = Boolean(
    search.trim() || subjectFilter || topicFilter || statusFilter || repeatedOnly
  );
  const allResolved =
    summary.total_unique_mistakes > 0 &&
    summary.unresolved_count === 0 &&
    summary.improving_count === 0;
  const totalPages = Math.max(1, Math.ceil(total / PER_PAGE));
  const batchCorrectCount = retryQueue
    ? retryQueue.results.filter((r) => r && r.is_correct).length
    : 0;
  const batchAnsweredCount = retryQueue ? retryQueue.results.filter(Boolean).length : 0;

  return (
    <div className="space-y-6">
      <BlueprintPanel className="p-6">
        <BlueprintPageHeader
          eyebrow="Practice"
          title="Mistake Notebook"
          description="Learn from your mistakes and practise what needs another look."
          actions={
            <>
              {(summary.unresolved_count > 0 || summary.improving_count > 0) && (
                <BlueprintButton
                  variant="primary"
                  size="sm"
                  disabled={startingBatch}
                  title="Start a server-controlled retry session using your current filters (answers stay hidden until you submit)."
                  onClick={handleStartBatchRetry}
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  {startingBatch ? "Starting..." : "Retry Mistakes"}
                </BlueprintButton>
              )}
              <BlueprintButton
                variant="secondary"
                size="sm"
                title="Open Practice & Quizzes to generate a fresh topic quiz."
                onClick={() => navigate("/dashboard/quizzes")}
              >
                Start Focused Practice
              </BlueprintButton>
            </>
          }
        />
      </BlueprintPanel>

      {/* Summary Metrics (always reflect the full notebook across all pages) */}
      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-text-muted">
          <span className="font-medium">
            Account-wide summary (all subjects &amp; topics)
          </span>
          {hasFilters && (
            <span>
              Filtered list below: {total} matching {total === 1 ? "mistake" : "mistakes"}
            </span>
          )}
        </div>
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
        <div className="col-span-2 sm:col-span-1">
          <BlueprintStat
            label="Repeated"
            value={summary.repeated_count}
            sublabel="Missed 2+ times"
          />
        </div>
      </div>
      </div>

      {/* Active Retry Panel (supports both single and batch retry sessions) */}
      {retryQueue && !retryQueue.showSummary && activeSession && (
        <div
          ref={retryPanelRef}
          tabIndex={-1}
          className="scroll-mt-20 outline-none"
          aria-label="Active retry session"
        >
        <BlueprintPanel cobalt className="p-5 sm:p-6 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0 flex-1">
              <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-white/80">
                {retryQueue.isBatch
                  ? `Batch Retry · Question ${retryQueue.index + 1} of ${retryQueue.sessions.length}`
                  : "Retry Session"}{" "}
                · {activeSession.subject_name} · {activeSession.canonical_topic}
              </p>
              <h3 className="mt-1 font-display text-base sm:text-lg font-bold text-white break-words">
                {activeSession.question_text}
              </h3>
            </div>
            <button
              type="button"
              onClick={closeRetry}
              className="rounded-full border border-white/30 bg-white/15 px-3 py-1 text-xs font-semibold text-white hover:bg-white/25 cursor-pointer shrink-0"
            >
              Close
            </button>
          </div>

          {retryQueue.isBatch && (
            <div className="space-y-1">
              <div className="flex items-center justify-between text-[11px] font-mono text-white/85">
                <span>
                  Progress: {batchAnsweredCount}/{retryQueue.sessions.length} answered
                </span>
                <span>Correct: {batchCorrectCount}</span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/20">
                <div
                  className="h-full rounded-full bg-white transition-all duration-300"
                  style={{
                    width: `${(batchAnsweredCount / retryQueue.sessions.length) * 100}%`,
                  }}
                />
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            {activeSession.options.map((opt, slot) => {
              const selected = retryQueue.selectedSlot === slot;
              const isCorrectSlot = activeResult && activeResult.correct_slot === slot;
              const isWrongPicked =
                activeResult && !activeResult.is_correct && activeResult.selected_slot === slot;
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
                  disabled={Boolean(activeResult)}
                  onClick={() =>
                    setRetryQueue((prev) => (prev ? { ...prev, selectedSlot: slot } : prev))
                  }
                  className={`rounded-xl border px-4 py-2.5 text-left text-sm transition break-words cursor-pointer disabled:cursor-default ${cls}`}
                >
                  {opt}
                </button>
              );
            })}
          </div>

          {!activeResult ? (
            <button
              type="button"
              disabled={retryQueue.selectedSlot === null || busyId === activeSession.mistake_id}
              onClick={handleSubmitRetry}
              className="rounded-full bg-white px-5 py-2 text-sm font-semibold text-[#073DF3] shadow-lg hover:bg-[#eef2ff] disabled:opacity-50 cursor-pointer"
            >
              {busyId === activeSession.mistake_id ? "Checking..." : "Submit Retry"}
            </button>
          ) : (
            <div className="rounded-xl border border-white/30 bg-white/12 p-4 text-sm text-white space-y-2">
              <p className="font-semibold">
                {activeResult.is_correct
                  ? `Correct! Status updated to ${
                      STATUS_META[activeResult.mistake.status]?.label ||
                      activeResult.mistake.status
                    }.`
                  : `Incorrect. Correct answer: ${activeResult.correct_answer_text}. Status reopened as Unresolved.`}
              </p>
              {activeResult.explanation && (
                <p className="text-xs text-white/90 break-words">{activeResult.explanation}</p>
              )}
              {activeResult.source_reference && (
                <p className="text-[11px] font-mono text-white/80">
                  Source: {activeResult.source_reference.document_title} (p.{" "}
                  {activeResult.source_reference.page_number})
                </p>
              )}
              {retryQueue.isBatch && (
                <div className="pt-1">
                  <button
                    type="button"
                    onClick={handleAdvanceRetry}
                    className="rounded-full bg-white px-4 py-1.5 text-xs font-semibold text-[#073DF3] hover:bg-[#eef2ff] cursor-pointer"
                  >
                    {retryQueue.index + 1 >= retryQueue.sessions.length
                      ? "Finish & View Summary"
                      : "Next Question →"}
                  </button>
                </div>
              )}
            </div>
          )}
        </BlueprintPanel>
        </div>
      )}

      {/* Batch Retry End-of-Session Summary */}
      {retryQueue && retryQueue.showSummary && (
        <BlueprintPanel cobalt className="p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-white/80">
                Batch Retry Complete
              </p>
              <h3 className="mt-1 font-display text-xl font-bold text-white">
                You answered {batchCorrectCount} of {retryQueue.sessions.length} correctly
              </h3>
            </div>
            <button
              type="button"
              onClick={() => {
                setRetryQueue(null);
                fetchAll();
              }}
              className="rounded-full bg-white px-4 py-1.5 text-xs font-semibold text-[#073DF3] hover:bg-[#eef2ff] cursor-pointer"
            >
              Done
            </button>
          </div>

          <ul className="space-y-2 text-xs text-white">
            {retryQueue.results.filter(Boolean).map((res, idx) => (
              <li
                key={res.session_id || idx}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/20 bg-white/10 px-3.5 py-2.5"
              >
                <span className="min-w-0 flex-1 break-words">
                  {idx + 1}. {res.mistake?.question_text}
                </span>
                <span className="font-mono shrink-0">
                  {res.is_correct ? "Correct" : "Incorrect"} ·{" "}
                  {STATUS_META[res.mistake?.status]?.label || res.mistake?.status}
                </span>
              </li>
            ))}
          </ul>
        </BlueprintPanel>
      )}

      {/* Filters */}
      <BlueprintPanel className="p-4 sm:p-5">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="relative lg:col-span-2">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted"
              aria-hidden="true"
            />
            <input
              type="search"
              aria-label="Search mistakes"
              value={search}
              onChange={(e) => handleFilterChange(setSearch)(e.target.value)}
              placeholder="Search question, topic, or explanation..."
              className="glass-input w-full rounded-xl py-2 pl-9 pr-3 text-sm"
            />
          </div>

          <select
            aria-label="Filter mistakes by subject"
            value={subjectFilter}
            onChange={(e) => handleSubjectChange(e.target.value)}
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
            aria-label="Filter mistakes by topic"
            value={topicFilter}
            onChange={(e) => handleFilterChange(setTopicFilter)(e.target.value)}
            className="glass-input rounded-xl px-3 py-2 text-sm"
          >
            <option value="">All Topics</option>
            {topics.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter mistakes by status"
            value={statusFilter}
            onChange={(e) => handleFilterChange(setStatusFilter)(e.target.value)}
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
            onChange={(e) => handleFilterChange(setSort)(e.target.value)}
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
              onChange={(e) => handleFilterChange(setRepeatedOnly)(e.target.checked)}
              className="accent-[#073DF3]"
            />
            <span>Repeated mistakes only (2+ times)</span>
          </label>
          <div className="flex items-center gap-3">
            {total > 0 && (
              <span className="font-mono text-text-muted">
                Showing {(page - 1) * PER_PAGE + 1}–{Math.min(page * PER_PAGE, total)} of {total}
              </span>
            )}
            {hasFilters && (
              <button
                type="button"
                onClick={() => {
                  setSearch("");
                  setSubjectFilter("");
                  setTopicFilter("");
                  setStatusFilter("");
                  setRepeatedOnly(false);
                  setPage(1);
                }}
                className="font-semibold text-accent-text hover:underline cursor-pointer"
              >
                Clear filters
              </button>
            )}
          </div>
        </div>
      </BlueprintPanel>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-sm font-medium text-rose-800 dark:text-rose-200"
        >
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
              title={
                hasFilters ? "No mistakes match your filters" : "Your mistake notebook is empty."
              }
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
            const isSkipped = m.last_selected_index === null;
            return (
              <BlueprintPanel key={m.id} className="p-5 space-y-3">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2 text-[11px]">
                      <span
                        className={`rounded-full border px-2.5 py-0.5 font-semibold ${meta.cls}`}
                      >
                        {meta.label}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 font-medium ${
                          isSkipped
                            ? "border-slate-500/30 bg-slate-500/10 text-slate-700 dark:text-slate-200"
                            : "border-rose-500/20 bg-rose-500/5 text-rose-700 dark:text-rose-200"
                        }`}
                      >
                        {isSkipped ? "Skipped" : "Incorrect"}
                      </span>
                      <span className="font-semibold text-accent-text">{m.subject_name}</span>
                      <span className="text-text-muted break-words">
                        &middot; {m.canonical_topic}
                      </span>
                      <span className="rounded-full border border-border-token bg-[var(--glass-bg-subtle)] px-2 py-0.5 font-mono text-text-muted">
                        Missed {m.mistake_count}×
                      </span>
                    </div>
                    <p className="text-sm font-semibold text-text-primary leading-snug break-words overflow-x-auto">
                      {m.question_text}
                    </p>
                    <p className="text-xs text-text-muted">
                      Last attempted: {new Date(m.last_incorrect_at).toLocaleDateString()} &middot;
                      Consecutive correct retries: {m.consecutive_correct_retries}/2
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <BlueprintButton
                      variant="primary"
                      size="sm"
                      disabled={busyId === m.id}
                      onClick={(e) => handleStartRetry(m.id, e.currentTarget)}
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
                      <div
                        className={`rounded-xl border p-3 ${
                          isSkipped
                            ? "border-slate-500/25 bg-slate-500/10"
                            : "border-rose-500/25 bg-rose-500/10"
                        }`}
                      >
                        <p
                          className={`font-semibold ${
                            isSkipped
                              ? "text-slate-700 dark:text-slate-200"
                              : "text-rose-800 dark:text-rose-200"
                          }`}
                        >
                          {isSkipped ? "Your Last Attempt (Skipped)" : "Your Last Answer"}
                        </p>
                        <p className="mt-1 text-text-primary break-words">
                          {m.last_selected_text || "Skipped (no answer selected)"}
                        </p>
                      </div>
                      <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/10 p-3">
                        <p className="font-semibold text-emerald-800 dark:text-emerald-200">
                          Correct Answer
                        </p>
                        <p className="mt-1 text-text-primary break-words">
                          {m.correct_answer_text}
                        </p>
                      </div>
                    </div>

                    {m.explanation && (
                      <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3">
                        <p className="font-semibold text-text-primary">Explanation</p>
                        <p className="mt-1 text-text-muted leading-relaxed break-words">
                          {m.explanation}
                        </p>
                      </div>
                    )}

                    {m.source_reference && (
                      <p className="font-mono text-[11px] text-accent-text break-words">
                        Source: {m.source_reference.document_title} (p.{" "}
                        {m.source_reference.page_number})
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
                        {m.linked_revision_card_id
                          ? "View / Linked in Smart Revision"
                          : "Add to Smart Revision"}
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
                          {timeline.slice(0, 8).map((occ) => (
                            <li
                              key={occ.id}
                              className="flex flex-wrap items-center justify-between gap-2"
                            >
                              <span className="capitalize break-words">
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

          {/* Pagination Controls */}
          {totalPages > 1 && (
            <nav
              aria-label="Mistake Notebook pagination"
              className="flex flex-wrap items-center justify-between gap-3 pt-2"
            >
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] px-3.5 py-2 text-xs font-semibold text-text-primary hover:border-accent disabled:opacity-40 cursor-pointer disabled:cursor-default"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                Previous
              </button>
              <span className="font-mono text-xs text-text-muted">
                Page {page} of {totalPages}
              </span>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="inline-flex items-center gap-1 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] px-3.5 py-2 text-xs font-semibold text-text-primary hover:border-accent disabled:opacity-40 cursor-pointer disabled:cursor-default"
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </nav>
          )}
        </div>
      )}
    </div>
  );
}
