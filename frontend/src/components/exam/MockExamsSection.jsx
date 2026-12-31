import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Flag,
  Grid2x2,
  Play,
  RotateCcw,
  ShieldAlert,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  abandonMockExamAttempt,
  getMockExamAttempt,
  getMockExamPattern,
  listMockExams,
  previewMockExam,
  saveMockExamResponse,
  startMockExam,
  submitMockExamAttempt,
} from "../../api/mockExams";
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

const STORAGE_KEY = "ai-study-pal-active-mock-attempt";

const MODES = [
  { id: "full_syllabus", label: "Full Syllabus", desc: "Balanced paper across extracted units." },
  { id: "university_pattern", label: "University Pattern", desc: "Guided by actual analyzed PYQ evidence." },
  { id: "weakness_based", label: "Weakness Based", desc: "Focuses on weak & high-priority topics." },
  { id: "survival_mock", label: "Survival Mock", desc: "High-impact questions for tight timelines." },
  { id: "custom", label: "Custom Exam", desc: "Full control over sections, counts & marks." },
];

function formatCountdown(sec) {
  const s = Math.max(0, Math.floor(sec));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const rem = s % 60;
  if (h > 0) return `${h}:${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
  return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export function MockExamsSection() {
  const navigate = useNavigate();
  const [subjects, setSubjects] = useState([]);
  const [exams, setExams] = useState([]);
  const [activeAttemptSummary, setActiveAttemptSummary] = useState(null);

  // Creation config
  const [subjectId, setSubjectId] = useState("");
  const [mode, setMode] = useState("full_syllabus");
  const [durationMinutes, setDurationMinutes] = useState("30");
  const [difficulty, setDifficulty] = useState("mixed");
  const [mcqCount, setMcqCount] = useState("3");
  const [shortCount, setShortCount] = useState("1");
  const [longCount, setLongCount] = useState("0");
  const [mcqMarks, setMcqMarks] = useState("1");
  const [shortMarks, setShortMarks] = useState("4");
  const [longMarks, setLongMarks] = useState("8");
  const [negEnabled, setNegEnabled] = useState(false);
  const [negPenalty, setNegPenalty] = useState("0.25");
  const [confirmAdjusted, setConfirmAdjusted] = useState(false);
  const [patternEvidence, setPatternEvidence] = useState(null);
  const [preview, setPreview] = useState(null);

  // Active / Review state
  const [detail, setDetail] = useState(null); // { attempt, exam, questions }
  const [currentIdx, setCurrentIdx] = useState(0);
  const [saveState, setSaveState] = useState("Saved");
  const [isOnline, setIsOnline] = useState(
    typeof navigator !== "undefined" ? navigator.onLine : true
  );
  const [timerWarning, setTimerWarning] = useState("");
  const warned5mRef = useRef(false);
  const warned1mRef = useRef(false);

  // Signal active timed examination so Corner Swing transition is bypassed during exam flow
  useEffect(() => {
    if (typeof document === "undefined") return undefined;
    const isActive = detail?.attempt?.status === "in_progress";
    document.body.dataset.mockExamActive = isActive ? "1" : "0";
    return () => {
      document.body.dataset.mockExamActive = "0";
    };
  }, [detail?.attempt?.status]);
  const [showSubmitModal, setShowSubmitModal] = useState(false);
  const [paletteOpenMobile, setPaletteOpenMobile] = useState(false);
  const [remainingSeconds, setRemainingSeconds] = useState(null);
  const serverOffsetMsRef = useRef(0);
  const seqMapRef = useRef({});
  const autoSubmittedRef = useRef(false);

  const [isLoading, setIsLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useRouteContextParams({
    subjects,
    onApplySubject: (id) => setSubjectId(id),
  });

  const applyDetail = useCallback((d) => {
    setDetail(d);
    autoSubmittedRef.current = false;
    if (d?.attempt?.server_time) {
      serverOffsetMsRef.current = Date.parse(d.attempt.server_time) - Date.now();
    }
    const seqs = {};
    (d?.questions || []).forEach((q) => {
      seqs[q.id] = q.response?.revision_seq || 0;
    });
    seqMapRef.current = seqs;
    if (d?.attempt?.status === "in_progress") {
      try {
        window.sessionStorage.setItem(STORAGE_KEY, d.attempt.id);
      } catch {
        // ignore storage errors
      }
    } else {
      try {
        window.sessionStorage.removeItem(STORAGE_KEY);
      } catch {
        // ignore storage errors
      }
    }
  }, []);

  const loadList = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [sRes, mRes] = await Promise.all([listSubjects(), listMockExams()]);
      const sList = sRes.subjects || [];
      setSubjects(sList);
      setExams(mRes.exams || []);
      setActiveAttemptSummary(mRes.active_attempt || null);
      if (!subjectId && sList.length > 0) setSubjectId(String(sList[0].id));

      let savedId = null;
      try {
        savedId = window.sessionStorage.getItem(STORAGE_KEY);
      } catch {
        savedId = null;
      }
      const resumeId = savedId || null;
      if (resumeId && !detail) {
        try {
          const attRes = await getMockExamAttempt(resumeId);
          if (attRes?.attempt) applyDetail(attRes);
        } catch {
          try {
            window.sessionStorage.removeItem(STORAGE_KEY);
          } catch {
            // ignore
          }
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load mock exams.");
    } finally {
      setIsLoading(false);
    }
  }, [subjectId, detail, applyDetail]);

  useEffect(() => {
    loadList();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    setPreview(null);
    setConfirmAdjusted(false);
  }, [subjectId, mode, difficulty, mcqCount, shortCount, longCount]);

  useEffect(() => {
    if (!subjectId) {
      setPatternEvidence(null);
      return;
    }
    let cancelled = false;
    getMockExamPattern(subjectId)
      .then((res) => {
        if (!cancelled) setPatternEvidence(res.pattern || null);
      })
      .catch(() => {
        if (!cancelled) setPatternEvidence(null);
      });
    return () => {
      cancelled = true;
    };
  }, [subjectId]);

  const handleSubmitExam = useCallback(
    async (silent = false) => {
      if (!detail?.attempt?.id) return;
      if (!silent) setBusy(true);
      setError("");
      try {
        const res = await submitMockExamAttempt(detail.attempt.id);
        applyDetail(res);
        setShowSubmitModal(false);
        setNotice(res.attempt.status === "expired" ? "Time expired. Exam finalized from saved answers." : "Examination submitted and graded.");
        const mRes = await listMockExams();
        setExams(mRes.exams || []);
        setActiveAttemptSummary(mRes.active_attempt || null);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not submit examination.");
      } finally {
        if (!silent) setBusy(false);
      }
    },
    [detail, applyDetail]
  );

  useEffect(() => {
    const onOnline = () => {
      setIsOnline(true);
      setSaveState((prev) => (prev.startsWith("Offline") ? "Back online — click retry or keep editing" : prev));
    };
    const onOffline = () => {
      setIsOnline(false);
      setSaveState("Offline — pending reconnect");
    };
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, []);

  // Server-synchronized countdown timer with non-repeating 5m / 1m warnings
  useEffect(() => {
    if (!detail || detail.attempt?.status !== "in_progress") {
      setRemainingSeconds(null);
      setTimerWarning("");
      warned5mRef.current = false;
      warned1mRef.current = false;
      return undefined;
    }
    const expiresMs = Date.parse(detail.attempt.expires_at);
    const tick = () => {
      const serverNow = Date.now() + serverOffsetMsRef.current;
      const secs = Math.max(0, Math.floor((expiresMs - serverNow) / 1000));
      setRemainingSeconds(secs);
      if (secs <= 60 && secs > 0 && !warned1mRef.current) {
        warned1mRef.current = true;
        setTimerWarning("1 minute remaining. Review your answers and submit before time expires.");
      } else if (secs <= 300 && secs > 60 && !warned5mRef.current) {
        warned5mRef.current = true;
        setTimerWarning("5 minutes remaining in this examination.");
      }
      if (secs <= 0 && !autoSubmittedRef.current) {
        autoSubmittedRef.current = true;
        getMockExamAttempt(detail.attempt.id)
          .then((res) => applyDetail(res))
          .catch(() => {});
      }
    };
    tick();
    const id = window.setInterval(tick, 1000);
    return () => window.clearInterval(id);
  }, [detail, applyDetail]);

  const buildPayload = () => ({
    subject_id: Number(subjectId),
    mode,
    duration_minutes: Number(durationMinutes),
    difficulty,
    mcq_count: Number(mcqCount),
    short_count: Number(shortCount),
    long_count: Number(longCount),
    mcq_marks: Number(mcqMarks),
    short_marks: Number(shortMarks),
    long_marks: Number(longMarks),
    negative_marking_enabled: negEnabled,
    negative_mark_penalty: negEnabled ? Number(negPenalty) : 0,
    score_floor_zero: true,
    confirm_adjusted: confirmAdjusted,
  });

  const handlePreview = async () => {
    if (!subjectId) {
      setError("Please select a subject.");
      return;
    }
    setBusy(true);
    setError("");
    setConfirmAdjusted(false);
    try {
      const res = await previewMockExam(buildPayload());
      setPreview(res.preview);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not preview mock exam.");
    } finally {
      setBusy(false);
    }
  };

  const handleStart = async () => {
    if (!subjectId) {
      setError("Please select a subject.");
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await startMockExam(buildPayload());
      setCurrentIdx(0);
      setPreview(null);
      setConfirmAdjusted(false);
      applyDetail(res);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not start mock exam.";
      if (msg.startsWith("SHORTFALL:")) {
        try {
          const pRes = await previewMockExam(buildPayload());
          setPreview(pRes.preview);
          setConfirmAdjusted(false);
          setNotice(
            `Only ${pRes.preview.available.total} of ${pRes.preview.requested.total} requested grounded questions are available. Review the breakdown below and confirm to start the adjusted exam.`
          );
          return;
        } catch {
          // Fall back to showing the original validation message
        }
      }
      setError(msg);
    } finally {
      setBusy(false);
    }
  };

  const persistResponse = async (question, patch) => {
    if (!detail || detail.attempt.status !== "in_progress") return;
    const nextSeq = (seqMapRef.current[question.id] || 0) + 1;
    seqMapRef.current[question.id] = nextSeq;
    const hasAnswerPatch =
      (patch.selected_index !== undefined && patch.selected_index !== null) ||
      (typeof patch.descriptive_text === "string" && patch.descriptive_text.trim().length > 0);
    const effectivePatch =
      question.or_group_id && (patch.or_selected || hasAnswerPatch)
        ? { ...patch, or_selected: true }
        : patch;
    setSaveState("Saving...");
    setDetail((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        questions: prev.questions.map((q) => {
          if (q.id === question.id) {
            return {
              ...q,
              response: {
                ...(q.response || {}),
                ...effectivePatch,
                ...(effectivePatch.or_selected ? { or_selected: true, or_standby: false } : {}),
                revision_seq: nextSeq,
              },
            };
          }
          if (effectivePatch.or_selected && question.or_group_id && q.or_group_id === question.or_group_id) {
            return {
              ...q,
              response: {
                ...(q.response || {}),
                or_selected: false,
                or_standby: true,
              },
            };
          }
          return q;
        }),
      };
    });
    try {
      await saveMockExamResponse(detail.attempt.id, question.id, {
        ...effectivePatch,
        revision_seq: nextSeq,
      });
      setSaveState(`Saved ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`);
    } catch (err) {
      if (err?.status === 409) {
        const refreshed = await getMockExamAttempt(detail.attempt.id);
        applyDetail(refreshed);
        setNotice("Time expired. Your last saved answers were finalized.");
      } else {
        setSaveState("Save failed — retry");
      }
    }
  };

  const handleResume = async (attemptId) => {
    setBusy(true);
    setError("");
    try {
      const res = await getMockExamAttempt(attemptId);
      setCurrentIdx(0);
      applyDetail(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load attempt.");
    } finally {
      setBusy(false);
    }
  };

  const handleAbandon = async () => {
    if (!detail?.attempt?.id) return;
    setBusy(true);
    try {
      await abandonMockExamAttempt(detail.attempt.id);
      try {
        window.sessionStorage.removeItem(STORAGE_KEY);
      } catch {
        // ignore
      }
      setDetail(null);
      setNotice("Attempt abandoned (excluded from academic mastery).");
      await loadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not abandon attempt.");
    } finally {
      setBusy(false);
    }
  };

  const stats = useMemo(() => {
    const qs = detail?.questions || [];
    let answered = 0;
    let marked = 0;
    qs.forEach((q) => {
      const r = q.response || {};
      const hasAns =
        q.question_type === "mcq"
          ? r.selected_index !== null && r.selected_index !== undefined
          : Boolean((r.descriptive_text || "").trim());
      if (hasAns) answered += 1;
      if (r.marked_for_review) marked += 1;
    });
    return { total: qs.length, answered, unanswered: Math.max(0, qs.length - answered), marked };
  }, [detail]);

  // ========== 1. ACTIVE EXAM INTERFACE (Distraction-Free) ==========
  if (detail && detail.attempt?.status === "in_progress") {
    const q = detail.questions[currentIdx];
    const resp = q?.response || {};
    const paletteContent = (
      <div className="space-y-4">
        <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3 text-center">
          <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-text-muted">Time Remaining</p>
          <p
            aria-live="polite"
            className={`mt-1 font-mono text-2xl font-bold ${
              remainingSeconds !== null && remainingSeconds <= 60 ? "text-rose-600 dark:text-rose-400" : "text-text-primary"
            }`}
          >
            {remainingSeconds !== null ? formatCountdown(remainingSeconds) : "--:--"}
          </p>
          <p className="mt-0.5 text-[11px] text-text-muted">{saveState}</p>
        </div>

        <div className="grid grid-cols-3 gap-2 text-center text-[11px]">
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 py-1.5">
            <p className="font-bold text-text-primary">{stats.answered}</p>
            <p className="text-text-muted">Answered</p>
          </div>
          <div className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] py-1.5">
            <p className="font-bold text-text-primary">{stats.unanswered}</p>
            <p className="text-text-muted">Left</p>
          </div>
          <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 py-1.5">
            <p className="font-bold text-text-primary">{stats.marked}</p>
            <p className="text-text-muted">Review</p>
          </div>
        </div>

        <div className="grid grid-cols-5 gap-2">
          {detail.questions.map((item, idx) => {
            const ir = item.response || {};
            const hasAns =
              item.question_type === "mcq"
                ? ir.selected_index !== null && ir.selected_index !== undefined
                : Boolean((ir.descriptive_text || "").trim());
            const isCur = idx === currentIdx;
            const cls =
              hasAns && ir.marked_for_review
                ? "border-emerald-600 bg-amber-500/25 text-text-primary underline decoration-emerald-600 decoration-2"
                : ir.marked_for_review
                ? "border-amber-500 bg-amber-500/20 text-amber-900 dark:text-amber-200"
                : ir.or_standby
                ? "border-dashed border-border-token bg-[var(--glass-bg-subtle)] text-text-muted opacity-75"
                : hasAns
                ? "border-emerald-500 bg-emerald-500/20 text-emerald-900 dark:text-emerald-200"
                : "border-border-token bg-[var(--glass-bg-subtle)] text-text-primary";
            return (
              <button
                key={item.id}
                type="button"
                aria-label={`Go to question ${idx + 1}${item.or_group_id ? ` (${item.or_label || "OR alternative"})` : ""}`}
                aria-current={isCur ? "step" : undefined}
                onClick={() => {
                  setCurrentIdx(idx);
                  setPaletteOpenMobile(false);
                }}
                className={`rounded-lg border py-2 text-xs font-semibold cursor-pointer ${cls} ${
                  isCur ? "ring-2 ring-[#073DF3] ring-offset-1" : ""
                }`}
              >
                {idx + 1}{item.or_group_id ? <span className="ml-0.5 text-[9px] opacity-80">·OR</span> : null}
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap gap-x-3 gap-y-1 text-[10px] text-text-muted pt-1">
          <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-sm border border-emerald-500 bg-emerald-500/25" />Answered</span>
          <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-sm border border-amber-500 bg-amber-500/25" />Review</span>
          <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-sm border border-emerald-600 bg-amber-500/25" />Ans+Rev</span>
          <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-sm border border-border-token bg-[var(--glass-bg-subtle)]" />Left</span>
          <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-sm ring-1 ring-[#073DF3]" />Current</span>
        </div>

        <div className="space-y-2 pt-2 border-t border-border-token">
          <BlueprintButton variant="primary" className="w-full" onClick={() => setShowSubmitModal(true)}>
            Submit Examination
          </BlueprintButton>
          <button
            type="button"
            onClick={() => {
              if (!document.fullscreenElement) {
                document.documentElement.requestFullscreen?.().catch(() => {});
              } else {
                document.exitFullscreen?.().catch(() => {});
              }
            }}
            className="w-full rounded-lg border border-border-token py-1.5 text-[11px] font-medium text-text-muted hover:text-text-primary cursor-pointer"
          >
            Toggle Fullscreen (Optional)
          </button>
          <div className="flex gap-2">
            <BlueprintButton
              variant="secondary"
              size="sm"
              className="flex-1"
              onClick={() => setDetail(null)}
            >
              Exit &amp; Resume
            </BlueprintButton>
            <BlueprintButton
              variant="secondary"
              size="sm"
              className="flex-1"
              onClick={handleAbandon}
              disabled={busy}
            >
              Abandon
            </BlueprintButton>
          </div>
        </div>
      </div>
    );

    return (
      <div className="space-y-4">
        {/* Mobile sticky bar */}
        <div className="sticky top-0 z-20 flex items-center justify-between gap-2 rounded-xl border border-border-token glass-surface px-3 py-2 lg:hidden">
          <div className="flex items-center gap-2 font-mono text-sm font-bold text-text-primary">
            <Clock className="h-4 w-4 text-accent-text" aria-hidden="true" />
            <span>{remainingSeconds !== null ? formatCountdown(remainingSeconds) : "--:--"}</span>
          </div>
          <span className="text-[11px] text-text-muted">{saveState}</span>
          <button
            type="button"
            onClick={() => setPaletteOpenMobile((v) => !v)}
            className="inline-flex items-center gap-1 rounded-lg border border-border-token px-2.5 py-1 text-xs font-semibold text-text-primary cursor-pointer"
          >
            <Grid2x2 className="h-3.5 w-3.5" aria-hidden="true" />
            Palette ({stats.answered}/{stats.total})
          </button>
        </div>

        {paletteOpenMobile && (
          <BlueprintPanel className="p-4 lg:hidden">{paletteContent}</BlueprintPanel>
        )}

        {(timerWarning || !isOnline) && (
          <div
            role="status"
            aria-live="polite"
            className={`flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-medium ${
              !isOnline
                ? "border-rose-500/35 bg-rose-500/10 text-rose-800 dark:text-rose-200"
                : "border-amber-500/35 bg-amber-500/10 text-amber-900 dark:text-amber-200"
            }`}
          >
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{!isOnline ? "You are offline. Changes may not save until reconnected; the server timer keeps running." : timerWarning}</span>
          </div>
        )}

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1fr_280px]">
          <BlueprintPanel className="p-5 sm:p-6 space-y-5">
            {q && (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-token pb-3">
                  <div>
                    <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-accent-text">
                      {q.section_name}
                    </p>
                    <h2 className="font-display text-lg font-bold text-text-primary">
                      Question {currentIdx + 1} of {detail.questions.length}
                    </h2>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    {q.or_group_id && (
                      <span className="rounded-full border border-[#073DF3]/40 bg-[#073DF3]/10 px-2.5 py-0.5 font-mono font-semibold text-accent-text">
                        OR · {q.or_label || "Alternative"}
                      </span>
                    )}
                    <span className="rounded-full border border-border-token bg-[var(--glass-bg-subtle)] px-2.5 py-0.5 font-mono text-text-primary">
                      {q.marks} {q.marks === 1 ? "mark" : "marks"}
                    </span>
                    <span className="rounded-full border border-border-token px-2.5 py-0.5 text-text-muted uppercase">
                      {q.question_type}
                    </span>
                  </div>
                </div>

                {q.or_group_id && (() => {
                  const siblings = detail.questions
                    .map((item, idx) => ({ item, idx }))
                    .filter(({ item }) => item.or_group_id === q.or_group_id);
                  if (siblings.length < 2) return null;
                  return (
                    <div
                      data-testid="or-alternative-banner"
                      className="rounded-xl border border-[#073DF3]/30 bg-[#073DF3]/5 p-3 space-y-2 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="font-semibold text-text-primary">
                          Internal Choice (OR): Attempt only one alternative — drafts are preserved if you switch.
                        </p>
                        {!resp.or_selected && (
                          <button
                            type="button"
                            onClick={() => persistResponse(q, { or_selected: true })}
                            className="rounded-lg bg-[#073DF3] px-2.5 py-1 font-semibold text-white hover:opacity-90 cursor-pointer"
                          >
                            Choose this alternative
                          </button>
                        )}
                        {resp.or_selected && (
                          <span className="rounded-full border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-0.5 font-semibold text-emerald-700 dark:text-emerald-300">
                            Selected for grading
                          </span>
                        )}
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {siblings.map(({ item, idx }) => {
                          const isSelectedAlt = Boolean(item.response?.or_selected);
                          const isCurrentAlt = item.id === q.id;
                          return (
                            <button
                              key={item.id}
                              type="button"
                              onClick={() => {
                                setCurrentIdx(idx);
                                if (!isSelectedAlt) {
                                  persistResponse(item, { or_selected: true });
                                }
                              }}
                              className={`rounded-lg border px-2.5 py-1 font-medium cursor-pointer transition ${
                                isCurrentAlt
                                  ? "border-[#073DF3] bg-[#073DF3]/15 text-text-primary"
                                  : "border-border-token bg-[var(--glass-bg-subtle)] text-text-muted hover:text-text-primary"
                              }`}
                            >
                              Q{idx + 1} · {item.or_label || `Option ${idx + 1}`}
                              {isSelectedAlt ? " (Active)" : ""}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  );
                })()}

                <p className="text-base leading-relaxed text-text-primary font-medium">{q.question_text}</p>

                {q.question_type === "mcq" ? (
                  <div className="space-y-2.5" role="radiogroup" aria-label={`Options for question ${currentIdx + 1}`}>
                    {(q.options || []).map((opt, oi) => {
                      const selected = resp.selected_index === oi;
                      return (
                        <button
                          key={oi}
                          type="button"
                          role="radio"
                          aria-checked={selected}
                          onClick={() => persistResponse(q, { selected_index: oi })}
                          className={`w-full rounded-xl border px-4 py-3 text-left text-sm transition cursor-pointer ${
                            selected
                              ? "border-[#073DF3] bg-[#073DF3]/10 text-text-primary font-semibold"
                              : "border-border-token bg-[var(--glass-bg-subtle)] text-text-primary hover:border-accent"
                          }`}
                        >
                          <span className="mr-2 font-mono text-xs text-text-muted">
                            {String.fromCharCode(65 + oi)}.
                          </span>
                          {opt}
                        </button>
                      );
                    })}
                  </div>
                ) : (
                  <div className="space-y-1.5">
                    <label htmlFor={`desc-${q.id}`} className="block text-xs font-semibold text-text-muted">
                      Your descriptive answer (autosaved)
                    </label>
                    <textarea
                      id={`desc-${q.id}`}
                      rows={q.question_type === "long" ? 8 : 5}
                      maxLength={6000}
                      value={resp.descriptive_text || ""}
                      onChange={(e) => persistResponse(q, { descriptive_text: e.target.value })}
                      placeholder="Write a clear, structured explanation covering key concepts and reasoning..."
                      className="glass-input w-full rounded-xl p-3 text-sm leading-relaxed"
                    />
                    <p className="text-[11px] text-text-muted">
                      {(resp.descriptive_text || "").length}/6000 characters
                    </p>
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-token pt-4">
                  <div className="flex flex-wrap gap-2">
                    <BlueprintButton
                      variant="secondary"
                      size="sm"
                      onClick={() =>
                        persistResponse(
                          q,
                          q.question_type === "mcq" ? { selected_index: null } : { descriptive_text: "" }
                        )
                      }
                    >
                      <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                      Clear
                    </BlueprintButton>
                    <BlueprintButton
                      variant="secondary"
                      size="sm"
                      onClick={() => persistResponse(q, { marked_for_review: !resp.marked_for_review })}
                    >
                      <Flag className="h-3.5 w-3.5" aria-hidden="true" />
                      {resp.marked_for_review ? "Unmark Review" : "Mark for Review"}
                    </BlueprintButton>
                  </div>
                  <div className="flex gap-2">
                    <BlueprintButton
                      variant="secondary"
                      size="sm"
                      disabled={currentIdx === 0}
                      onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
                    >
                      Previous
                    </BlueprintButton>
                    <BlueprintButton
                      variant="primary"
                      size="sm"
                      disabled={currentIdx >= detail.questions.length - 1}
                      onClick={() => setCurrentIdx((i) => Math.min(detail.questions.length - 1, i + 1))}
                    >
                      Next
                    </BlueprintButton>
                  </div>
                </div>
              </>
            )}
          </BlueprintPanel>

          <BlueprintPanel className="hidden p-5 lg:block h-fit sticky top-20">{paletteContent}</BlueprintPanel>
        </div>

        {/* Submission confirmation modal */}
        {showSubmitModal && (
          <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
            <BlueprintPanel className="w-full max-w-md p-6 space-y-4">
              <h3 className="font-display text-lg font-bold text-text-primary">Submit Examination?</h3>
              <p className="text-sm text-text-muted">
                You have answered <strong>{stats.answered}</strong> of <strong>{stats.total}</strong> questions
                ({stats.unanswered} unanswered, {stats.marked} marked for review). Once submitted, answers cannot be edited.
              </p>
              <div className="flex justify-end gap-2">
                <BlueprintButton variant="secondary" size="sm" onClick={() => setShowSubmitModal(false)}>
                  Keep Working
                </BlueprintButton>
                <BlueprintButton variant="primary" size="sm" disabled={busy} onClick={() => handleSubmitExam(false)}>
                  {busy ? "Grading..." : "Confirm Submit"}
                </BlueprintButton>
              </div>
            </BlueprintPanel>
          </div>
        )}
      </div>
    );
  }

  // ========== 2. SUBMITTED / EXPIRED RESULTS & REVIEW ==========
  if (detail && (detail.attempt?.status === "submitted" || detail.attempt?.status === "expired")) {
    const res = detail.attempt.result_summary || {};
    return (
      <div className="space-y-6">
        <BlueprintPanel className="p-6">
          <BlueprintPageHeader
            eyebrow={detail.attempt.status === "expired" ? "Exam Expired & Finalized" : "Exam Results"}
            title={detail.exam.title}
            description={`Formula: ${res.formula || "Reconciled objective and estimated descriptive marks."}`}
            actions={
              <div className="flex flex-wrap gap-2 print:hidden">
                <BlueprintButton variant="secondary" size="sm" onClick={() => window.print()}>
                  Print / Save PDF
                </BlueprintButton>
                <BlueprintButton variant="secondary" size="sm" onClick={() => { setDetail(null); loadList(); }}>
                  Back to Mock Exams
                </BlueprintButton>
              </div>
            }
          />

          <div className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <BlueprintStat
              label="Total Marks"
              value={`${res.total_earned_marks ?? 0} / ${res.maximum_marks ?? 0}`}
              sublabel={`${res.marks_percent ?? 0}% marks`}
              tone="primary"
            />
            <BlueprintStat
              label="Objective Accuracy"
              value={res.objective_accuracy_percent !== null && res.objective_accuracy_percent !== undefined ? `${res.objective_accuracy_percent}%` : "N/A"}
              sublabel={`${res.mcq_correct ?? 0}/${res.mcq_attempted ?? 0} MCQs correct`}
              tone="success"
            />
            <BlueprintStat
              label="Negative Deducted"
              value={`-${res.negative_marks_deducted ?? 0}`}
              sublabel={`${res.attempted_questions ?? 0}/${res.total_questions ?? 0} attempted`}
              tone="orange"
            />
            <BlueprintStat
              label="Est. Descriptive"
              value={`${res.estimated_descriptive_marks ?? 0} / ${res.descriptive_max_marks ?? 0}`}
              sublabel={res.pending_review_marks > 0 ? `${res.pending_review_marks} pending review` : "Estimated offline"}
            />
          </div>

          {(res.section_breakdown?.length > 0 || res.topic_breakdown?.length > 0) && (
            <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2 text-xs">
              {res.section_breakdown?.length > 0 && (
                <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3 space-y-1.5">
                  <p className="font-semibold text-text-primary">Section-wise Breakdown</p>
                  {res.section_breakdown.map((s) => (
                    <div key={s.section_name} className="flex justify-between gap-2 text-text-muted">
                      <span className="truncate">{s.section_name}</span>
                      <span className="font-mono text-text-primary">{s.earned_marks} / {s.total_marks}</span>
                    </div>
                  ))}
                </div>
              )}
              {res.topic_breakdown?.length > 0 && (
                <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3 space-y-1.5">
                  <p className="font-semibold text-text-primary">Topic-wise Breakdown</p>
                  {res.topic_breakdown.map((t) => (
                    <div key={t.topic} className="flex justify-between gap-2 text-text-muted">
                      <span className="truncate">{t.topic}</span>
                      <span className="font-mono text-text-primary">{t.earned} / {t.max}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="mt-4 flex flex-wrap gap-2 print:hidden">
            <BlueprintButton
              variant="secondary"
              size="sm"
              onClick={() => navigate(detail.exam.subject_id ? `/dashboard/mistakes?subject_id=${detail.exam.subject_id}` : "/dashboard/mistakes")}
            >
              Review Mistakes
            </BlueprintButton>
            <BlueprintButton
              variant="secondary"
              size="sm"
              onClick={() => navigate(detail.exam.subject_id ? `/dashboard/adaptive?subject_id=${detail.exam.subject_id}` : "/dashboard/adaptive")}
            >
              Start Focused Practice
            </BlueprintButton>
            <BlueprintButton variant="secondary" size="sm" onClick={() => navigate("/dashboard/planner")}>
              Update Study Plan
            </BlueprintButton>
          </div>
        </BlueprintPanel>

        <div className="space-y-3">
          {(detail.questions || []).map((q, idx) => {
            const r = q.response || {};
            const fb = r.feedback || {};
            return (
              <BlueprintPanel key={q.id} className="p-5 space-y-2.5 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-xs text-accent-text">
                    Q{idx + 1} · {q.canonical_topic} · {q.question_type.toUpperCase()}
                    {q.or_group_id ? ` · OR (${q.or_label || "Alt"})` : ""}
                  </span>
                  <span className="rounded-full border border-border-token bg-[var(--glass-bg-subtle)] px-2.5 py-0.5 font-mono text-xs font-semibold text-text-primary">
                    {r.grading_status === "skipped_or_alternative"
                      ? "OR Alternative — Not Counted"
                      : r.awarded_marks !== null && r.awarded_marks !== undefined
                      ? `${r.awarded_marks} / ${q.marks} marks`
                      : `Pending / ${q.marks}`}
                  </span>
                </div>
                <p className="font-medium text-text-primary">{q.question_text}</p>
                {q.question_type === "mcq" ? (
                  <p className="text-xs text-text-muted">
                    Your answer:{" "}
                    <strong className="text-text-primary">
                      {r.selected_index !== null && r.selected_index !== undefined ? q.options?.[r.selected_index] : "Unattempted"}
                    </strong>{" "}
                    · Correct:{" "}
                    <strong className="text-emerald-700 dark:text-emerald-300">
                      {q.options?.[q.correct_index]}
                    </strong>
                  </p>
                ) : (
                  <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3 space-y-2 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="font-semibold text-text-primary">
                        {fb.estimated_label || "Offline descriptive review"}
                      </p>
                      {fb.evidence_sufficiency && (
                        <span className="rounded-full border border-border-token px-2 py-0.5 font-mono text-[10px] uppercase text-text-muted">
                          Evidence: {fb.evidence_sufficiency}
                        </span>
                      )}
                    </div>
                    {fb.rubric_breakdown?.length > 0 && (
                      <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-3">
                        {fb.rubric_breakdown.map((d) => (
                          <div key={d.dimension} className="rounded-lg border border-border-token bg-surface-elevated px-2.5 py-1.5 flex justify-between gap-2">
                            <span className="text-text-muted">{d.dimension}</span>
                            <span className="font-mono font-semibold text-text-primary">{d.awarded}/{d.max}</span>
                          </div>
                        ))}
                      </div>
                    )}
                    {fb.covered_concepts?.length > 0 && (
                      <p className="text-emerald-800 dark:text-emerald-300">
                        <strong>Covered concepts:</strong> {fb.covered_concepts.join(", ")}
                      </p>
                    )}
                    {fb.missing_concepts?.length > 0 && (
                      <p className="text-amber-800 dark:text-amber-300">
                        <strong>Missing concepts:</strong> {fb.missing_concepts.join(", ")}
                      </p>
                    )}
                    {fb.suggested_improvement && (
                      <p className="text-text-muted">
                        <strong className="text-text-primary">Suggested improvement:</strong> {fb.suggested_improvement}
                      </p>
                    )}
                    {fb.feedback && <p className="text-text-muted">{fb.feedback}</p>}
                    {q.model_answer && (
                      <p className="text-text-primary">
                        <strong>Grounded reference excerpt:</strong> {q.model_answer}
                      </p>
                    )}
                  </div>
                )}
                {q.source_reference?.document_title && (
                  <p className="font-mono text-[11px] text-text-muted">
                    Source: {q.source_reference.document_title}
                    {q.source_reference.page_number ? ` · p. ${q.source_reference.page_number}` : ""}
                  </p>
                )}
              </BlueprintPanel>
            );
          })}
        </div>
      </div>
    );
  }

  // ========== 3. CREATION & HISTORY SCREEN ==========
  return (
    <div className="space-y-6">
      <BlueprintPanel className="p-6 space-y-5">
        <BlueprintPageHeader
          eyebrow="Practice"
          title="Mock Exams"
          description="Timed, server-authoritative mock examinations grounded in your lecture notes, question bank, and PYQ history."
          actions={
            activeAttemptSummary ? (
              <BlueprintButton variant="primary" size="sm" onClick={() => handleResume(activeAttemptSummary.id)}>
                <Play className="h-3.5 w-3.5" aria-hidden="true" />
                Resume Active Exam
              </BlueprintButton>
            ) : null
          }
        />

        {notice && (
          <div className="flex items-center gap-2 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-800 dark:text-emerald-200">
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{notice}</span>
          </div>
        )}
        {error && (
          <div role="alert" className="flex items-center gap-2 rounded-xl border border-rose-500/35 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-800 dark:text-rose-200">
            <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {/* Mode cards */}
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
          {MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setMode(m.id)}
              className={`rounded-xl border p-3 text-left transition cursor-pointer ${
                mode === m.id
                  ? "border-[#073DF3] bg-[#073DF3]/10 text-text-primary"
                  : "border-border-token bg-[var(--glass-bg-subtle)] text-text-primary hover:border-accent"
              }`}
            >
              <p className="text-xs font-bold">{m.label}</p>
              <p className="mt-0.5 text-[11px] text-text-muted">{m.desc}</p>
            </button>
          ))}
        </div>

        {/* Labeled Config Grid */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-1">
            <label htmlFor="me-subject" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">Subject</label>
            <select id="me-subject" value={subjectId} onChange={(e) => setSubjectId(e.target.value)} className="glass-input w-full rounded-xl px-3 py-2 text-sm">
              <option value="">Select subject</option>
              {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </div>
          <div className="space-y-1">
            <label htmlFor="me-duration" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">Duration (minutes)</label>
            <input id="me-duration" type="number" min="5" max="360" value={durationMinutes} onChange={(e) => setDurationMinutes(e.target.value)} className="glass-input w-full rounded-xl px-3 py-2 text-sm" />
          </div>
          <div className="space-y-1">
            <label htmlFor="me-difficulty" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">Difficulty</label>
            <select id="me-difficulty" value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="glass-input w-full rounded-xl px-3 py-2 text-sm">
              <option value="mixed">Mixed</option>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </div>
          <div className="space-y-1">
            <label htmlFor="me-mcq-count" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">MCQ Count</label>
            <input id="me-mcq-count" type="number" min="0" max="40" value={mcqCount} onChange={(e) => setMcqCount(e.target.value)} className="glass-input w-full rounded-xl px-3 py-2 text-sm" />
          </div>
          <div className="space-y-1">
            <label htmlFor="me-mcq-marks" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">Marks / MCQ</label>
            <input id="me-mcq-marks" type="number" min="0.5" step="0.5" value={mcqMarks} onChange={(e) => setMcqMarks(e.target.value)} className="glass-input w-full rounded-xl px-3 py-2 text-sm" />
          </div>
          <div className="space-y-1">
            <label htmlFor="me-short-count" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">Short Answers</label>
            <input id="me-short-count" type="number" min="0" max="40" value={shortCount} onChange={(e) => setShortCount(e.target.value)} className="glass-input w-full rounded-xl px-3 py-2 text-sm" />
          </div>
          <div className="space-y-1">
            <label htmlFor="me-short-marks" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">Marks / Short</label>
            <input id="me-short-marks" type="number" min="0.5" step="0.5" value={shortMarks} onChange={(e) => setShortMarks(e.target.value)} className="glass-input w-full rounded-xl px-3 py-2 text-sm" />
          </div>
          <div className="space-y-1">
            <label htmlFor="me-long-count" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">Long Answers</label>
            <input id="me-long-count" type="number" min="0" max="40" value={longCount} onChange={(e) => setLongCount(e.target.value)} className="glass-input w-full rounded-xl px-3 py-2 text-sm" />
          </div>
          {Number(longCount) > 0 && (
            <div className="space-y-1">
              <label htmlFor="me-long-marks" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">Marks / Long</label>
              <input id="me-long-marks" type="number" min="0.5" step="0.5" value={longMarks} onChange={(e) => setLongMarks(e.target.value)} className="glass-input w-full rounded-xl px-3 py-2 text-sm" />
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs">
          <label className="inline-flex items-center gap-2 text-text-muted cursor-pointer">
            <input type="checkbox" checked={negEnabled} onChange={(e) => setNegEnabled(e.target.checked)} className="accent-[#073DF3]" />
            <span>Enable MCQ negative marking</span>
          </label>
          {negEnabled && (
            <label className="inline-flex items-center gap-2 text-text-muted">
              <span>Penalty per wrong MCQ:</span>
              <input
                type="number"
                min="0"
                step="0.25"
                value={negPenalty}
                onChange={(e) => setNegPenalty(e.target.value)}
                aria-label="Negative mark penalty"
                className="glass-input w-20 rounded-lg px-2 py-1 text-xs"
              />
            </label>
          )}
        </div>

        {patternEvidence && (
          <p className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] px-3.5 py-2 text-xs text-text-muted">
            <strong className="text-text-primary">PYQ Pattern Evidence:</strong> {patternEvidence.note}
          </p>
        )}

        {preview && (
          <div className="rounded-xl border border-[#073DF3]/35 bg-[#073DF3]/5 p-4 space-y-2 text-xs">
            <p className="font-semibold text-text-primary">
              Preview: {preview.available.total} of {preview.requested.total} requested questions available · Total Marks: {preview.total_marks}
            </p>
            <p className="text-text-muted">
              MCQs: {preview.available.mcq}/{preview.requested.mcq} · Short: {preview.available.short}/{preview.requested.short} · Long: {preview.available.long}/{preview.requested.long}
            </p>
            {preview.has_shortfall && (
              <div className="flex items-start gap-2 rounded-lg border border-amber-500/35 bg-amber-500/10 p-2.5 text-amber-900 dark:text-amber-200">
                <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
                <label className="cursor-pointer space-y-1">
                  <span className="block">
                    Fewer grounded questions are available than requested. Confirm below to start the adjusted examination (no questions will be fabricated).
                  </span>
                  <span className="inline-flex items-center gap-2 font-semibold">
                    <input
                      type="checkbox"
                      checked={confirmAdjusted}
                      onChange={(e) => setConfirmAdjusted(e.target.checked)}
                      className="accent-[#073DF3]"
                    />
                    Confirm adjusted exam ({preview.available.total} questions, {preview.total_marks} marks)
                  </span>
                </label>
              </div>
            )}
          </div>
        )}

        <div className="flex flex-wrap gap-2">
          <BlueprintButton variant="secondary" size="sm" disabled={busy || !subjectId} onClick={handlePreview}>
            Preview Exam
          </BlueprintButton>
          <BlueprintButton
            variant="primary"
            size="sm"
            disabled={busy || !subjectId || Boolean(preview?.has_shortfall && !confirmAdjusted) || preview?.available?.total === 0}
            onClick={handleStart}
          >
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            {busy ? "Preparing..." : "Start Examination"}
          </BlueprintButton>
        </div>
      </BlueprintPanel>

      {/* Past Exams */}
      {isLoading ? (
        <Skeleton className="h-24 w-full rounded-2xl" />
      ) : exams.length === 0 ? (
        <BlueprintPanel className="p-6">
          <BlueprintEmptyState
            icon={<Clock className="h-5 w-5" aria-hidden="true" />}
            title="No mock exams yet"
            description="Upload explanatory PDFs or add validated quiz questions, preview your mock exam, and start a timed practice paper."
          />
        </BlueprintPanel>
      ) : (
        <div className="space-y-3">
          {exams.map((ex) => {
            const att = ex.latest_attempt;
            return (
              <BlueprintPanel key={ex.id} className="p-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-display text-sm font-bold text-text-primary">{ex.title}</p>
                  <p className="text-xs text-text-muted">
                    {ex.subject_name} · {ex.question_count} Qs · {ex.total_marks} marks · {ex.duration_minutes} min
                    {att?.result_summary ? ` · Score: ${att.result_summary.total_earned_marks}/${att.result_summary.maximum_marks}` : ""}
                  </p>
                </div>
                {att && (
                  <BlueprintButton
                    variant={att.status === "in_progress" ? "primary" : "secondary"}
                    size="sm"
                    onClick={() => handleResume(att.id)}
                  >
                    {att.status === "in_progress" ? "Resume Exam" : "View Results"}
                  </BlueprintButton>
                )}
              </BlueprintPanel>
            );
          })}
        </div>
      )}
    </div>
  );
}
