import {
  ArrowRight,
  Brain,
  CheckCircle2,
  Play,
  RefreshCw,
  RotateCcw,
  Sparkles,
  Upload,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  abandonAdaptiveSession,
  getAdaptiveRecommendations,
  getAdaptiveSession,
  startAdaptiveSession,
  submitAdaptiveAnswer,
} from "../../api/adaptive";
import { listSubjects } from "../../api/subjects";
import { useRouteContextParams } from "../../hooks/useRouteContextParams";
import {
  BlueprintButton,
  BlueprintEmptyState,
  BlueprintPageHeader,
  BlueprintPanel,
} from "../blueprint/BlueprintPrimitives";
import { Skeleton } from "../ui";

const STORAGE_KEY = "ai-study-pal-active-adaptive-session-id";

const DIFF_LABELS = {
  easy: "Easy",
  medium: "Medium",
  hard: "Hard",
};

const MODE_LABELS = {
  diagnostic: "Diagnostic",
  foundational: "Foundational practice",
  conceptual: "Conceptual practice",
  concept_transfer: "Concept transfer",
  application: "Application",
  retention: "Retention check",
};

const MASTERY_CLS = {
  weak: "border-rose-500/30 bg-rose-500/10 text-rose-800 dark:text-rose-200",
  developing: "border-amber-500/30 bg-amber-500/12 text-amber-800 dark:text-amber-200",
  strong: "border-emerald-500/30 bg-emerald-500/12 text-emerald-800 dark:text-emerald-200",
  untested: "border-border-token bg-[var(--glass-bg-subtle)] text-text-muted",
};

export function AdaptivePracticeSection() {
  const navigate = useNavigate();
  const [recommendations, setRecommendations] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [activeSummary, setActiveSummary] = useState(null);

  const [subjectId, setSubjectId] = useState("");
  const [questionCount, setQuestionCount] = useState("10");
  const [difficulty, setDifficulty] = useState("");
  const [focusTopic, setFocusTopic] = useState("");

  useRouteContextParams({
    subjects,
    onApplySubject: (id) => setSubjectId(id),
    onApplyTopic: (t) => setFocusTopic(t),
  });

  const [session, setSession] = useState(null);
  const [selectedIdx, setSelectedIdx] = useState(null);
  const [currentOrder, setCurrentOrder] = useState(0);
  const [lastFeedback, setLastFeedback] = useState(null);

  const [isLoading, setIsLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const activePanelRef = useRef(null);

  const loadRecommendations = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [recRes, subjRes] = await Promise.all([
        getAdaptiveRecommendations(subjectId),
        listSubjects(),
      ]);
      setRecommendations(recRes.recommendations || []);
      setActiveSummary(recRes.active_session || null);
      setSubjects(subjRes.subjects || []);

      // Auto-resume stored in-progress session on reload
      let savedId = null;
      try {
        savedId = window.sessionStorage.getItem(STORAGE_KEY);
      } catch {
        savedId = null;
      }
      const resumeId = savedId || recRes.active_session?.id || null;
      if (resumeId && !session) {
        try {
          const sRes = await getAdaptiveSession(resumeId);
          if (sRes.session && sRes.session.status === "in_progress") {
            setSession(sRes.session);
            const firstOpen = (sRes.session.items || []).findIndex((it) => !it.answered);
            setCurrentOrder(firstOpen >= 0 ? firstOpen : 0);
            try {
              window.sessionStorage.setItem(STORAGE_KEY, sRes.session.id);
            } catch {
              // ignore storage errors
            }
          } else {
            try {
              window.sessionStorage.removeItem(STORAGE_KEY);
            } catch {
              // ignore
            }
          }
        } catch {
          try {
            window.sessionStorage.removeItem(STORAGE_KEY);
          } catch {
            // ignore
          }
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load adaptive recommendations.");
    } finally {
      setIsLoading(false);
    }
  }, [subjectId, session]);

  useEffect(() => {
    loadRecommendations();
  }, [loadRecommendations]);

  const handleStart = async (overrides = {}) => {
    setBusy(true);
    setError("");
    setNotice("");
    setLastFeedback(null);
    setSelectedIdx(null);
    try {
      const res = await startAdaptiveSession({
        subjectId: overrides.subjectId ?? subjectId,
        questionCount: overrides.questionCount ?? questionCount,
        focusTopic: overrides.focusTopic ?? focusTopic,
        difficulty: overrides.difficulty ?? difficulty,
      });
      const created = res.session;
      if (!created || (created.items || []).length === 0) {
        setNotice(
          "No validated questions are available yet for those filters. Upload lecture notes or add questions in Practice & Quizzes."
        );
        return;
      }
      setSession(created);
      setCurrentOrder(0);
      try {
        window.sessionStorage.setItem(STORAGE_KEY, created.id);
      } catch {
        // ignore
      }
      setTimeout(() => {
        activePanelRef.current?.scrollIntoView?.({ behavior: "smooth", block: "start" });
        activePanelRef.current?.focus?.({ preventScroll: true });
      }, 40);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to start adaptive session.");
    } finally {
      setBusy(false);
    }
  };

  const handleResume = async () => {
    if (!activeSummary) return;
    setBusy(true);
    setError("");
    try {
      const res = await getAdaptiveSession(activeSummary.id);
      if (res.session) {
        setSession(res.session);
        const firstOpen = (res.session.items || []).findIndex((it) => !it.answered);
        setCurrentOrder(firstOpen >= 0 ? firstOpen : 0);
        try {
          window.sessionStorage.setItem(STORAGE_KEY, res.session.id);
        } catch {
          // ignore
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not resume session.");
    } finally {
      setBusy(false);
    }
  };

  const currentItem = session?.items?.[currentOrder] || null;

  const handleSubmit = async () => {
    if (!session || !currentItem || selectedIdx === null || currentItem.answered) return;
    setBusy(true);
    setError("");
    try {
      const res = await submitAdaptiveAnswer(session.id, currentItem.id, selectedIdx);
      const { item, session: updatedSummary, saved_to_mistake_notebook } = res.result;
      setSession((prev) => {
        if (!prev) return prev;
        const nextItems = prev.items.map((it) => (it.id === item.id ? item : it));
        return { ...prev, ...updatedSummary, items: nextItems };
      });
      setLastFeedback({
        ...item,
        saved_to_mistake_notebook,
      });
      if (updatedSummary.status === "completed") {
        try {
          window.sessionStorage.removeItem(STORAGE_KEY);
        } catch {
          // ignore
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit answer.");
    } finally {
      setBusy(false);
    }
  };

  const handleNext = () => {
    if (!session) return;
    setSelectedIdx(null);
    setLastFeedback(null);
    const nextIdx = currentOrder + 1;
    if (nextIdx < session.items.length) {
      setCurrentOrder(nextIdx);
    }
  };

  const handleExit = () => {
    setSession(null);
    setLastFeedback(null);
    setSelectedIdx(null);
    loadRecommendations();
  };

  const handleAbandon = async () => {
    if (!session) return;
    setBusy(true);
    try {
      await abandonAdaptiveSession(session.id);
      try {
        window.sessionStorage.removeItem(STORAGE_KEY);
      } catch {
        // ignore
      }
      setSession(null);
      setLastFeedback(null);
      setSelectedIdx(null);
      setNotice("Session ended without affecting your quiz accuracy.");
      loadRecommendations();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not abandon session.");
    } finally {
      setBusy(false);
    }
  };

  const topRec = recommendations[0] || null;
  const hasBankQuestions = recommendations.some((r) => r.available_bank_questions > 0);
  const hasUploadedNotes = recommendations.some((r) => r.has_uploaded_notes);
  const canPractice = hasBankQuestions || hasUploadedNotes;
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const progressPct =
    session && session.actual_count > 0
      ? Math.round((session.answered_count / session.actual_count) * 100)
      : 0;

  return (
    <div className="space-y-6">
      <BlueprintPanel className="p-6">
        <BlueprintPageHeader
          eyebrow="Practice"
          title="Adaptive Practice"
          description="Practise what needs attention, based on your learning history."
          actions={
            !session && activeSummary ? (
              <BlueprintButton variant="primary" size="sm" onClick={handleResume} disabled={busy}>
                <Play className="h-3.5 w-3.5" aria-hidden="true" />
                Resume Session ({activeSummary.answered_count}/{activeSummary.actual_count})
              </BlueprintButton>
            ) : !session && canPractice ? (
              <BlueprintButton
                variant="primary"
                size="sm"
                onClick={() => handleStart()}
                disabled={busy}
                title="Start an adaptive practice session using your highest-priority topics and available notes/bank questions."
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                Start Adaptive Session
              </BlueprintButton>
            ) : null
          }
        />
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
          role="status"
          className="rounded-xl border border-accent/30 bg-accent/10 px-4 py-3 text-sm font-medium text-text-primary"
        >
          {notice}
        </div>
      )}

      {/* Active Distraction-Free Adaptive Session */}
      {session && session.status === "in_progress" && currentItem && (
        <div ref={activePanelRef} tabIndex={-1} className="scroll-mt-20 outline-none">
          <BlueprintPanel cobalt className="p-4 sm:p-6 space-y-4 sm:space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5 min-w-0">
                <span className="rounded-full bg-white/18 px-2.5 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-white">
                  Q{currentOrder + 1}/{session.actual_count}
                </span>
                <span className="rounded-full border border-white/25 bg-white/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-white/95">
                  {DIFF_LABELS[currentItem.difficulty] || currentItem.difficulty}
                </span>
                {currentItem.is_concept_transfer && (
                  <span className="rounded-full border border-white/30 bg-white/15 px-2 py-0.5 text-[10px] font-semibold text-white">
                    Concept Transfer
                  </span>
                )}
                {!currentItem.is_concept_transfer && currentItem.selection_group === "related_topic" && (
                  <span className="rounded-full border border-white/30 bg-white/12 px-2 py-0.5 text-[10px] font-semibold text-white">
                    Related Topic
                  </span>
                )}
                {currentItem.selection_group === "diagnostic" && (
                  <span className="rounded-full border border-white/30 bg-white/12 px-2 py-0.5 text-[10px] font-semibold text-white">
                    Diagnostic
                  </span>
                )}
                {currentItem.selection_group === "retention" && (
                  <span className="rounded-full border border-white/30 bg-white/12 px-2 py-0.5 text-[10px] font-semibold text-white">
                    Retention
                  </span>
                )}
                {currentItem.is_identical_retry && (
                  <span className="rounded-full border border-amber-300/40 bg-amber-500/20 px-2 py-0.5 text-[10px] font-semibold text-white">
                    Standard Retry
                  </span>
                )}
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  type="button"
                  onClick={handleExit}
                  className="rounded-full border border-white/30 bg-white/15 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-white/25 cursor-pointer"
                >
                  Save &amp; Exit
                </button>
                <button
                  type="button"
                  onClick={handleAbandon}
                  disabled={busy}
                  className="rounded-full border border-white/25 bg-transparent px-2.5 py-1 text-[11px] font-medium text-white/85 hover:bg-white/15 cursor-pointer"
                >
                  End
                </button>
              </div>
            </div>
            <div className="space-y-0.5">
              <p className="text-[11px] font-medium text-white/85 break-words">
                <span className="sr-only">Question {currentOrder + 1} of {session.actual_count} · </span>
                {currentItem.subject_name} &middot; {currentItem.canonical_topic}
              </p>
              {session.actual_count < session.requested_count && (
                <p className="text-[11px] text-amber-100">
                  {plural(session.actual_count, "source-grounded question")} available out of{" "}
                  {session.requested_count} requested.
                </p>
              )}
            </div>

            <div className="space-y-1">
              <div className="flex items-center justify-between text-[11px] font-mono text-white/85">
                <span>Progress: {session.answered_count}/{session.actual_count} answered</span>
                <span>{progressPct}%</span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/20">
                <div
                  className="h-full rounded-full bg-white transition-all duration-300"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
            </div>

            <h3 className="font-display text-base sm:text-xl font-bold text-white leading-snug break-words">
              {currentItem.question_text.replace(/^\[[^\]]+\]\s*/, "")}
            </h3>
            <p className="text-xs text-white/80">{currentItem.selection_reason}</p>

            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {currentItem.options.map((opt, idx) => {
                const answered = currentItem.answered;
                const isSelected = answered ? currentItem.selected_index === idx : selectedIdx === idx;
                const isCorrectOpt = answered && currentItem.correct_index === idx;
                const isWrongPick = answered && !currentItem.is_correct && currentItem.selected_index === idx;

                let cls = "border-white/25 bg-white/10 text-white hover:bg-white/20";
                if (isCorrectOpt) {
                  cls = "border-emerald-300 bg-emerald-500 text-white font-semibold";
                } else if (isWrongPick) {
                  cls = "border-rose-300 bg-rose-500 text-white font-semibold";
                } else if (isSelected) {
                  cls = "border-white bg-white text-[#073DF3] font-semibold";
                }
                return (
                  <button
                    key={idx}
                    type="button"
                    disabled={answered}
                    onClick={() => setSelectedIdx(idx)}
                    className={`rounded-xl border px-4 py-3 text-left text-sm transition break-words cursor-pointer disabled:cursor-default ${cls}`}
                  >
                    {opt}
                  </button>
                );
              })}
            </div>

            {!currentItem.answered ? (
              <button
                type="button"
                disabled={selectedIdx === null || busy}
                onClick={handleSubmit}
                className="rounded-full bg-white px-5 py-2 text-sm font-semibold text-[#073DF3] shadow-lg hover:bg-[#eef2ff] disabled:opacity-50 cursor-pointer"
              >
                {busy ? "Checking..." : "Submit Answer"}
              </button>
            ) : (
              <div className="rounded-xl border border-white/30 bg-white/12 p-4 text-sm text-white space-y-2">
                <p className="font-semibold">
                  {currentItem.is_correct
                    ? "Correct!"
                    : `Incorrect. Correct answer: ${currentItem.correct_answer_text}.`}
                </p>
                {currentItem.explanation && (
                  <p className="text-xs text-white/90 break-words">{currentItem.explanation}</p>
                )}
                {currentItem.source_reference && currentItem.source_reference.document_title && (
                  <p className="font-mono text-[11px] text-white/80">
                    {currentItem.question_origin === "grounded_pdf"
                      ? "Generated from notes: "
                      : "Source: "}
                    {currentItem.source_reference.document_title}
                    {currentItem.source_reference.page_number
                      ? ` (p. ${currentItem.source_reference.page_number})`
                      : ""}
                  </p>
                )}
                {!currentItem.source_reference?.document_title && currentItem.question_origin && (
                  <p className="font-mono text-[11px] text-white/80">
                    Origin: {currentItem.question_origin === "grounded_pdf" ? "Generated from uploaded notes" : "Question Bank"}
                  </p>
                )}
                {lastFeedback?.saved_to_mistake_notebook && (
                  <p className="text-xs font-medium text-amber-200">
                    Saved to your Mistake Notebook for targeted retry.
                  </p>
                )}
                <div className="pt-1">
                  <button
                    type="button"
                    onClick={handleNext}
                    className="rounded-full bg-white px-4 py-1.5 text-xs font-semibold text-[#073DF3] hover:bg-[#eef2ff] cursor-pointer"
                  >
                    {currentOrder + 1 >= session.actual_count
                      ? "View Session Summary"
                      : "Next Question →"}
                  </button>
                </div>
              </div>
            )}
          </BlueprintPanel>
        </div>
      )}

      {/* Completed Session Summary */}
      {session && session.status === "completed" && (
        <BlueprintPanel className="p-6 space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-accent-text">
                Session Complete
              </p>
              <h3 className="mt-1 font-display text-2xl font-bold text-text-primary">
                Score: {session.correct_count}/{session.actual_count} ({session.score_percent}%)
              </h3>
              <p className="mt-1 text-sm text-text-muted">
                {plural(session.newly_recorded_mistakes, "newly recorded mistake")} added to your Mistake Notebook.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <BlueprintButton
                variant="primary"
                size="sm"
                onClick={() => {
                  setSession(null);
                  loadRecommendations();
                }}
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                Back to Recommendations
              </BlueprintButton>
              <BlueprintButton
                variant="secondary"
                size="sm"
                onClick={() => navigate("/dashboard/mistakes")}
              >
                Open Mistake Notebook
              </BlueprintButton>
            </div>
          </div>

          {(session.topic_breakdown || []).length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">
                Topic-wise Breakdown
              </p>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {session.topic_breakdown.map((tb, idx) => (
                  <div
                    key={idx}
                    className="flex items-center justify-between rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] px-4 py-2.5 text-xs"
                  >
                    <div className="min-w-0">
                      <p className="font-semibold text-text-primary truncate">
                        {tb.canonical_topic}
                      </p>
                      <p className="text-text-muted">
                        {tb.subject_name}
                        {tb.concept_transfer_count > 0
                          ? ` · ${tb.concept_transfer_count} transfer`
                          : ""}
                      </p>
                    </div>
                    <span className="font-mono font-semibold text-accent-text shrink-0">
                      {tb.correct}/{tb.answered} ({tb.accuracy_percent}%)
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">
              Review Answers
            </p>
            {(session.items || []).map((it, idx) => (
              <div
                key={it.id}
                className={`rounded-xl border p-4 text-xs space-y-1 ${
                  it.is_correct
                    ? "border-emerald-500/25 bg-emerald-500/8"
                    : "border-rose-500/25 bg-rose-500/8"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-text-primary">
                    {idx + 1}. {it.question_text}
                  </span>
                  <span
                    className={`font-mono font-semibold ${
                      it.is_correct
                        ? "text-emerald-700 dark:text-emerald-300"
                        : "text-rose-700 dark:text-rose-300"
                    }`}
                  >
                    {it.is_correct ? "Correct" : "Incorrect"}
                  </span>
                </div>
                <p className="text-text-muted">
                  Correct: <span className="text-text-primary font-medium">{it.correct_answer_text}</span>
                </p>
                {it.explanation && <p className="text-text-muted">{it.explanation}</p>}
              </div>
            ))}
          </div>
        </BlueprintPanel>
      )}

      {/* Main Planning & Recommendations View (hidden during active session) */}
      {!session && (
        <>
          {isLoading ? (
            <div className="space-y-3" aria-busy="true">
              <Skeleton className="h-36 w-full rounded-2xl" />
              <Skeleton className="h-28 w-full rounded-2xl" />
            </div>
          ) : !canPractice ? (
            <BlueprintPanel className="p-6">
              <BlueprintEmptyState
                icon={<Brain className="h-5 w-5" aria-hidden="true" />}
                title="Ready to build your adaptive practice"
                description="Add subjects, upload explanatory lecture notes, or create validated questions in Practice & Quizzes so the Adaptive Learning Engine can compose personalized diagnostic and concept-transfer sessions."
                actionLabel="Upload Materials"
                onAction={() => navigate("/dashboard/materials")}
              />
              <div className="mt-4 flex justify-center">
                <BlueprintButton
                  variant="secondary"
                  size="sm"
                  onClick={() => navigate("/dashboard/quizzes")}
                >
                  <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                  Go to Practice &amp; Quizzes
                </BlueprintButton>
              </div>
            </BlueprintPanel>
          ) : (
            <>
              {/* A. Personalized Practice Highlight Panel */}
              {topRec && (
                <BlueprintPanel cobalt className="p-6 space-y-3">
                  <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-white/80">
                    Recommended Next Focus
                  </p>
                  <h2 className="font-display text-2xl font-bold text-white">
                    {topRec.canonical_topic}
                  </h2>
                  <p className="text-sm text-white/90 max-w-2xl">
                    {topRec.primary_reason} Recommended:{" "}
                    <strong>{MODE_LABELS[topRec.recommended_mode] || topRec.recommended_mode}</strong>{" "}
                    ({DIFF_LABELS[topRec.recommended_difficulty] || topRec.recommended_difficulty}).
                  </p>
                  <div className="pt-1 flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        handleStart({
                          subjectId: String(topRec.subject_id),
                          focusTopic: topRec.canonical_topic,
                          difficulty: topRec.recommended_difficulty,
                        })
                      }
                      className="inline-flex items-center gap-2 rounded-full bg-white px-5 py-2 text-sm font-semibold text-[#073DF3] shadow-lg hover:bg-[#eef2ff] cursor-pointer"
                    >
                      Start Adaptive Session
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                </BlueprintPanel>
              )}

              {/* C. Session Configuration */}
              <BlueprintPanel className="p-5 space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-display text-base font-bold text-text-primary">
                    Configure Session
                  </h3>
                  <span className="font-mono text-[11px] text-text-muted">
                    Answers hidden until submit
                  </span>
                </div>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <select
                    aria-label="Adaptive subject"
                    value={subjectId}
                    onChange={(e) => setSubjectId(e.target.value)}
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
                    aria-label="Adaptive question count"
                    value={questionCount}
                    onChange={(e) => setQuestionCount(e.target.value)}
                    className="glass-input rounded-xl px-3 py-2 text-sm"
                  >
                    <option value="5">5 questions</option>
                    <option value="10">10 questions</option>
                    <option value="15">15 questions</option>
                    <option value="20">20 questions</option>
                  </select>

                  <select
                    aria-label="Adaptive difficulty"
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value)}
                    className="glass-input rounded-xl px-3 py-2 text-sm"
                  >
                    <option value="">Recommended Difficulty</option>
                    <option value="easy">Easy (Foundational)</option>
                    <option value="medium">Medium (Conceptual)</option>
                    <option value="hard">Hard (Application)</option>
                  </select>

                  <input
                    type="text"
                    aria-label="Optional focus topic"
                    value={focusTopic}
                    onChange={(e) => setFocusTopic(e.target.value)}
                    placeholder="Optional focus topic..."
                    className="glass-input rounded-xl px-3 py-2 text-sm"
                  />
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <BlueprintButton
                    variant="primary"
                    size="sm"
                    disabled={busy}
                    onClick={() => handleStart()}
                  >
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    {busy ? "Preparing..." : "Build & Start Session"}
                  </BlueprintButton>
                </div>
              </BlueprintPanel>

              {/* B. Topics Needing Attention */}
              <div className="space-y-3">
                <h3 className="font-display text-base font-bold text-text-primary">
                  Topics Needing Attention
                </h3>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {recommendations.slice(0, 8).map((rec) => {
                    const mCls = MASTERY_CLS[rec.mastery_status] || MASTERY_CLS.untested;
                    return (
                      <BlueprintPanel
                        key={`${rec.subject_id}:${rec.canonical_topic}`}
                        className="p-4 flex flex-col justify-between gap-3"
                      >
                        <div className="space-y-1.5">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-accent-text">
                              {rec.subject_name}
                            </span>
                            <span
                              className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold capitalize ${mCls}`}
                            >
                              {rec.mastery_status}
                            </span>
                          </div>
                          <h4 className="font-display text-sm font-bold text-text-primary">
                            {rec.canonical_topic}
                          </h4>
                          <p className="text-xs text-text-muted leading-relaxed">
                            {rec.primary_reason}
                          </p>
                          <p className="font-mono text-[10px] text-text-muted">
                            Recommended: {MODE_LABELS[rec.recommended_mode] || rec.recommended_mode} ·{" "}
                            {DIFF_LABELS[rec.recommended_difficulty] || rec.recommended_difficulty} ·
                            Priority {Math.round(rec.priority_score * 100)}
                          </p>
                        </div>
                        <div className="flex items-center justify-between gap-2 pt-1">
                          <span className="text-[11px] text-text-muted">
                            {rec.available_bank_questions > 0
                              ? plural(rec.available_bank_questions, "bank question")
                              : rec.has_uploaded_notes
                              ? "Auto-generates from notes"
                              : "No evidence yet"}
                          </span>
                          <BlueprintButton
                            variant="secondary"
                            size="sm"
                            disabled={busy || (rec.available_bank_questions === 0 && !rec.has_uploaded_notes)}
                            onClick={() =>
                              handleStart({
                                subjectId: String(rec.subject_id),
                                focusTopic: rec.canonical_topic,
                                difficulty: rec.recommended_difficulty,
                                questionCount: 5,
                              })
                            }
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                            Practise
                          </BlueprintButton>
                        </div>
                      </BlueprintPanel>
                    );
                  })}
                </div>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
