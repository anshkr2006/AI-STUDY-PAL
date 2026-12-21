import {
  AlertTriangle,
  CalendarClock,
  ChevronDown,
  ChevronUp,
  Compass,
  Play,
  Search,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getExamPriorityTopics, previewExamStudyPlan } from "../../api/examPriority";
import { listSubjects } from "../../api/subjects";
import {
  BlueprintButton,
  BlueprintEmptyState,
  BlueprintPageHeader,
  BlueprintPanel,
  BlueprintStat,
} from "../blueprint/BlueprintPrimitives";
import { Skeleton } from "../ui";

const TIER_META = {
  critical: {
    label: "Critical",
    cls: "border-rose-500/35 bg-rose-500/12 text-rose-800 dark:text-rose-200",
  },
  high: {
    label: "High",
    cls: "border-orange-500/35 bg-orange-500/12 text-orange-800 dark:text-orange-200",
  },
  medium: {
    label: "Medium",
    cls: "border-amber-500/35 bg-amber-500/12 text-amber-800 dark:text-amber-200",
  },
  revision_ready: {
    label: "Revision Ready",
    cls: "border-emerald-500/35 bg-emerald-500/12 text-emerald-800 dark:text-emerald-200",
  },
  low: {
    label: "Low",
    cls: "border-border-token bg-[var(--glass-bg-subtle)] text-text-muted",
  },
};

export function ExamPrioritiesSection() {
  const navigate = useNavigate();
  const [subjects, setSubjects] = useState([]);
  const [topics, setTopics] = useState([]);
  const [summary, setSummary] = useState({
    total_topics: 0,
    critical_count: 0,
    high_count: 0,
    needs_practice_count: 0,
    revision_ready_count: 0,
    estimated_total_hours: 0,
    total_analyzed_papers: 0,
  });
  const [examContext, setExamContext] = useState({
    exam_date: null,
    days_remaining: null,
    daily_hours: 3,
    available_hours: null,
    effective_survival_mode: false,
  });

  // Filters & exam config (temporary preview settings unless saved via Planner/Subjects)
  const [subjectId, setSubjectId] = useState("");
  const [examDate, setExamDate] = useState("");
  const [dailyHours, setDailyHours] = useState("3");
  const [reserveHours, setReserveHours] = useState("0");
  const [totalMarks, setTotalMarks] = useState("");
  const [targetMarks, setTargetMarks] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [masteryFilter, setMasteryFilter] = useState("");
  const [repeatedPyqOnly, setRepeatedPyqOnly] = useState(false);
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("priority");

  const [expandedKey, setExpandedKey] = useState(null);
  const [preview, setPreview] = useState(null);
  const [previewBusy, setPreviewBusy] = useState(false);

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");

  const validateConfig = useCallback(() => {
    const dh = Number(dailyHours);
    if (dailyHours !== "" && (Number.isNaN(dh) || dh < 0 || dh > 24)) {
      return "Daily study hours must be between 0 and 24.";
    }
    const rh = Number(reserveHours);
    if (reserveHours !== "" && (Number.isNaN(rh) || rh < 0 || rh > 200)) {
      return "Revision reserve must be between 0 and 200 hours.";
    }
    const tm = totalMarks !== "" ? Number(totalMarks) : null;
    const tg = targetMarks !== "" ? Number(targetMarks) : null;
    if (tm !== null && (Number.isNaN(tm) || tm <= 0)) {
      return "Max exam marks must be greater than 0.";
    }
    if (tg !== null && (Number.isNaN(tg) || tg < 0)) {
      return "Target marks cannot be negative.";
    }
    if (tm !== null && tg !== null && tg > tm) {
      return "Target marks cannot exceed max exam marks.";
    }
    return "";
  }, [dailyHours, reserveHours, totalMarks, targetMarks]);

  const buildContextRoute = (route, topic) => {
    const qs = new URLSearchParams();
    if (topic?.subject_id) qs.set("subject_id", String(topic.subject_id));
    if (topic?.canonical_topic) qs.set("topic", topic.canonical_topic);
    const s = qs.toString();
    return s ? `${route}?${s}` : route;
  };

  const loadData = useCallback(async () => {
    const cfgErr = validateConfig();
    if (cfgErr) {
      setError(cfgErr);
      setIsLoading(false);
      return;
    }
    setIsLoading(true);
    setError("");
    try {
      const [sRes, pRes] = await Promise.all([
        listSubjects(),
        getExamPriorityTopics({
          subject_id: subjectId,
          exam_date: examDate,
          daily_hours: dailyHours,
          revision_reserve_hours: reserveHours,
          total_marks: totalMarks,
          target_marks: targetMarks,
          priority: priorityFilter,
          mastery: masteryFilter,
          repeated_pyq: repeatedPyqOnly ? "true" : "",
          search,
          sort,
        }),
      ]);
      setSubjects(sRes.subjects || []);
      setTopics(pRes.topics || []);
      if (pRes.summary) setSummary(pRes.summary);
      if (pRes.exam_context) setExamContext(pRes.exam_context);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load exam priorities.");
    } finally {
      setIsLoading(false);
    }
  }, [
    subjectId,
    examDate,
    dailyHours,
    reserveHours,
    totalMarks,
    targetMarks,
    priorityFilter,
    masteryFilter,
    repeatedPyqOnly,
    search,
    sort,
    validateConfig,
  ]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handlePreviewPlan = async () => {
    const cfgErr = validateConfig();
    if (cfgErr) {
      setError(cfgErr);
      return;
    }
    setPreviewBusy(true);
    setError("");
    try {
      const res = await previewExamStudyPlan({
        subject_id: subjectId || null,
        exam_date: examDate || examContext.exam_date || null,
        daily_hours: Number(dailyHours) || 3,
        revision_reserve_hours: Number(reserveHours) || 0,
        total_marks: totalMarks !== "" ? Number(totalMarks) : null,
        target_marks: targetMarks !== "" ? Number(targetMarks) : null,
      });
      setPreview(res.preview);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate time-budget preview.");
    } finally {
      setPreviewBusy(false);
    }
  };

  const hasFilters = Boolean(
    subjectId || priorityFilter || masteryFilter || repeatedPyqOnly || search.trim()
  );

  return (
    <div className="space-y-6">
      <BlueprintPanel className="p-6">
        <BlueprintPageHeader
          eyebrow="Planning"
          title="Exam Priorities"
          description="Evidence-grounded topic ranking combining PYQ history, learning gaps, coverage, and remaining exam time."
          actions={
            <>
              <BlueprintButton
                variant="primary"
                size="sm"
                disabled={previewBusy || summary.total_topics === 0}
                onClick={handlePreviewPlan}
              >
                <CalendarClock className="h-3.5 w-3.5" aria-hidden="true" />
                {previewBusy ? "Calculating..." : "Preview Study Plan"}
              </BlueprintButton>
              <BlueprintButton
                variant="secondary"
                size="sm"
                onClick={() => navigate("/dashboard/planner")}
              >
                Open Study Planner
              </BlueprintButton>
            </>
          }
        />

        {/* Labeled Exam Config Bar (temporary preview settings) */}
        <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <div className="space-y-1">
            <label htmlFor="ep-subject" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">
              Subject
            </label>
            <select
              id="ep-subject"
              aria-label="Exam priority subject"
              value={subjectId}
              onChange={(e) => setSubjectId(e.target.value)}
              className="glass-input w-full rounded-xl px-3 py-2 text-sm"
            >
              <option value="">All Subjects</option>
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1">
            <label htmlFor="ep-exam-date" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">
              Exam date
            </label>
            <input
              id="ep-exam-date"
              type="date"
              aria-label="Exam date"
              value={examDate}
              onChange={(e) => setExamDate(e.target.value)}
              className="glass-input w-full rounded-xl px-3 py-2 text-sm"
            />
          </div>

          <div className="space-y-1">
            <label htmlFor="ep-daily-hours" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">
              Daily study hours (hrs/day)
            </label>
            <input
              id="ep-daily-hours"
              type="number"
              min="0"
              max="24"
              step="0.5"
              aria-label="Daily study hours"
              value={dailyHours}
              onChange={(e) => setDailyHours(e.target.value)}
              placeholder="e.g. 3"
              className="glass-input w-full rounded-xl px-3 py-2 text-sm"
            />
          </div>

          <div className="space-y-1">
            <label htmlFor="ep-reserve-hours" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">
              Revision reserve (hrs)
            </label>
            <input
              id="ep-reserve-hours"
              type="number"
              min="0"
              max="200"
              step="0.5"
              aria-label="Revision reserve hours"
              value={reserveHours}
              onChange={(e) => setReserveHours(e.target.value)}
              placeholder="e.g. 2"
              className="glass-input w-full rounded-xl px-3 py-2 text-sm"
            />
          </div>

          <div className="space-y-1">
            <label htmlFor="ep-total-marks" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">
              Max exam marks (optional)
            </label>
            <input
              id="ep-total-marks"
              type="number"
              min="1"
              step="1"
              aria-label="Max exam marks"
              value={totalMarks}
              onChange={(e) => setTotalMarks(e.target.value)}
              placeholder="e.g. 100"
              className="glass-input w-full rounded-xl px-3 py-2 text-sm"
            />
          </div>

          <div className="space-y-1">
            <label htmlFor="ep-target-marks" className="block text-[11px] font-semibold uppercase tracking-wide text-text-muted">
              Target marks (optional)
            </label>
            <input
              id="ep-target-marks"
              type="number"
              min="0"
              step="1"
              aria-label="Target marks"
              value={targetMarks}
              onChange={(e) => setTargetMarks(e.target.value)}
              placeholder="e.g. 80"
              className="glass-input w-full rounded-xl px-3 py-2 text-sm"
            />
          </div>
        </div>
        <p className="mt-2.5 text-[11px] text-text-muted">
          Temporary preview settings (does not overwrite saved plans). Exam date &amp; daily hours set your prep budget (exam day excluded); revision reserve is held back for final review; target marks guide planning only and never guarantee exam scores.
        </p>

        {examContext.effective_survival_mode && (
          <div className="mt-3 flex items-start gap-2 rounded-xl border border-orange-500/35 bg-orange-500/10 px-3.5 py-2.5 text-xs text-orange-900 dark:text-orange-200">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
            <span>
              Survival Mode is active automatically because your exam is 7 days away or fewer (exam day excluded from available prep budget).
            </span>
          </div>
        )}
      </BlueprintPanel>

      {/* Summary Metrics */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <BlueprintStat
          label="Critical Topics"
          value={summary.critical_count}
          sublabel={`${summary.high_count} high priority`}
          tone="orange"
        />
        <BlueprintStat
          label="Need Practice"
          value={summary.needs_practice_count}
          sublabel={`${summary.total_topics} tracked topics`}
          tone="primary"
        />
        <BlueprintStat
          label="Revision Ready"
          value={summary.revision_ready_count}
          sublabel="Strong & up to date"
          tone="success"
        />
        <BlueprintStat
          label="Est. Workload"
          value={`${summary.estimated_total_hours}h`}
          sublabel={
            examContext.available_hours !== null
              ? `${examContext.available_hours}h available (${examContext.days_remaining}d left)`
              : "Set exam date for budget"
          }
        />
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-sm font-medium text-rose-800 dark:text-rose-200">
          {error}
        </div>
      )}

      {/* Read-Only Time-Budget Preview */}
      {preview && (
        <BlueprintPanel cobalt className="p-5 sm:p-6 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-white/80">
                Read-Only Study Plan Preview · No Changes Saved
              </p>
              <h3 className="mt-1 font-display text-lg font-bold text-white">
                {preview.budget_hours !== null
                  ? `Allocated ${preview.allocated_hours}h of ${preview.budget_hours}h available`
                  : `Total estimated workload: ${preview.allocated_hours}h`}
              </h3>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => navigate("/dashboard/planner")}
                className="rounded-full bg-white px-4 py-1.5 text-xs font-semibold text-[#073DF3] hover:bg-[#eef2ff] cursor-pointer"
              >
                Create Study Plan
              </button>
              <button
                type="button"
                onClick={() => setPreview(null)}
                className="rounded-full border border-white/30 bg-white/15 px-3 py-1.5 text-xs font-semibold text-white hover:bg-white/25 cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>

          {preview.capacity_warning && (
            <p className="rounded-xl border border-amber-300/40 bg-amber-500/20 px-3.5 py-2 text-xs text-white">
              {preview.capacity_warning}
            </p>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs text-white">
            {[
              { key: "study_first", label: "Study First" },
              { key: "practise_next", label: "Practise Next" },
              { key: "quick_revision", label: "Quick Revision" },
              { key: "remaining_topics", label: "Outside Budget" },
            ].map((grp) => {
              const items = preview.groups?.[grp.key] || [];
              return (
                <div key={grp.key} className="rounded-xl border border-white/20 bg-white/10 p-3 space-y-1.5">
                  <p className="font-mono text-[10px] uppercase tracking-wider text-white/80">
                    {grp.label} ({items.length})
                  </p>
                  {items.length === 0 ? (
                    <p className="text-white/65">None</p>
                  ) : (
                    <ul className="space-y-1">
                      {items.slice(0, 5).map((it) => (
                        <li key={`${it.subject_id}:${it.canonical_topic}`} className="truncate">
                          {it.canonical_topic} · ~{it.estimated_minutes}m
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              );
            })}
          </div>
        </BlueprintPanel>
      )}

      {/* Filters */}
      <BlueprintPanel className="p-4 sm:p-5">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted" aria-hidden="true" />
            <input
              type="search"
              aria-label="Search exam priority topics"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search topic, subject, or unit..."
              className="glass-input w-full rounded-xl py-2 pl-9 pr-3 text-sm"
            />
          </div>

          <select
            aria-label="Filter by priority"
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="glass-input rounded-xl px-3 py-2 text-sm"
          >
            <option value="">All Priorities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
            <option value="revision_ready">Revision Ready</option>
          </select>

          <select
            aria-label="Filter by mastery"
            value={masteryFilter}
            onChange={(e) => setMasteryFilter(e.target.value)}
            className="glass-input rounded-xl px-3 py-2 text-sm"
          >
            <option value="">All Mastery</option>
            <option value="weak">Weak</option>
            <option value="developing">Developing</option>
            <option value="strong">Strong</option>
            <option value="untested">Untested</option>
          </select>

          <select
            aria-label="Sort exam priority topics"
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            className="glass-input rounded-xl px-3 py-2 text-sm"
          >
            <option value="priority">Sort: Priority</option>
            <option value="duration">Sort: Shortest Time</option>
          </select>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
          <label className="inline-flex items-center gap-2 text-text-muted cursor-pointer">
            <input
              type="checkbox"
              checked={repeatedPyqOnly}
              onChange={(e) => setRepeatedPyqOnly(e.target.checked)}
              className="accent-[#073DF3]"
            />
            <span>Repeated PYQ topics only (2+ distinct papers)</span>
          </label>
          {hasFilters && (
            <button
              type="button"
              onClick={() => {
                setSubjectId("");
                setPriorityFilter("");
                setMasteryFilter("");
                setRepeatedPyqOnly(false);
                setSearch("");
              }}
              className="font-semibold text-accent-text hover:underline cursor-pointer"
            >
              Clear filters
            </button>
          )}
        </div>
      </BlueprintPanel>

      {/* Topic List / Empty State */}
      {isLoading ? (
        <div className="space-y-3" aria-busy="true">
          <Skeleton className="h-28 w-full rounded-2xl" />
          <Skeleton className="h-28 w-full rounded-2xl" />
        </div>
      ) : topics.length === 0 ? (
        <BlueprintPanel className="p-6">
          <BlueprintEmptyState
            icon={<Compass className="h-5 w-5" aria-hidden="true" />}
            title={hasFilters ? "No topics match your filters" : "No exam priority data yet"}
            description={
              hasFilters
                ? "Try clearing filters to view all tracked syllabus and practice topics."
                : "Add subjects, upload syllabus/notes/PYQ PDFs, or take a quiz to compute explainable exam preparation priorities."
            }
            actionLabel="Manage Subjects"
            onAction={() => navigate("/dashboard/subjects")}
          />
        </BlueprintPanel>
      ) : (
        <div className="space-y-3">
          {topics.map((t) => {
            const key = `${t.subject_id}:${t.canonical_topic}`;
            const meta = TIER_META[t.priority_tier] || TIER_META.low;
            const expanded = expandedKey === key;
            const pyq = t.pyq_evidence || {};
            return (
              <BlueprintPanel key={key} className="p-5 space-y-3">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2 text-[11px]">
                      <span className={`rounded-full border px-2.5 py-0.5 font-semibold ${meta.cls}`}>
                        {meta.label}
                      </span>
                      <span className="font-semibold text-accent-text">{t.subject_name}</span>
                      {t.unit_name && <span className="text-text-muted">&middot; {t.unit_name}</span>}
                      <span className="rounded-full border border-border-token bg-[var(--glass-bg-subtle)] px-2 py-0.5 font-mono text-text-muted">
                        {t.estimated_duration_label}
                      </span>
                    </div>
                    <h4 className="font-display text-base font-bold text-text-primary break-words">
                      {t.canonical_topic}
                    </h4>
                    <p className="text-xs text-text-muted">
                      {t.reasons?.[0]}
                      {pyq.total_analyzed_papers > 0 && pyq.distinct_papers_count > 0
                        ? ` · PYQ: ${pyq.distinct_papers_count}/${pyq.total_analyzed_papers} papers`
                        : ""}
                      {t.coverage_score !== null ? ` · Notes: ${Math.round(t.coverage_score * 100)}%` : ""}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <BlueprintButton
                      variant="primary"
                      size="sm"
                      onClick={() => navigate(buildContextRoute(t.recommended_action?.route || "/dashboard/adaptive", t))}
                    >
                      <Play className="h-3.5 w-3.5" aria-hidden="true" />
                      {t.recommended_action?.label || "Practise now"}
                    </BlueprintButton>
                    <button
                      type="button"
                      aria-expanded={expanded}
                      onClick={(e) => {
                        const opening = !expanded;
                        setExpandedKey(opening ? key : null);
                        if (opening) {
                          const btn = e.currentTarget;
                          const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
                          setTimeout(() => {
                            btn.closest("[class*='rounded']")?.scrollIntoView?.({
                              behavior: reduced ? "auto" : "smooth",
                              block: "nearest",
                            });
                          }, 60);
                        }
                      }}
                      className="inline-flex items-center gap-1 rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-1.5 text-xs font-medium text-text-primary hover:border-accent cursor-pointer"
                    >
                      <span>Why this priority?</span>
                      {expanded ? (
                        <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : (
                        <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                    </button>
                  </div>
                </div>

                {expanded && (
                  <div className="border-t border-border-token pt-3 space-y-2.5 text-xs">
                    <ul className="list-disc pl-5 space-y-1 text-text-primary">
                      {(t.reasons || []).map((r, i) => (
                        <li key={i}>{r}</li>
                      ))}
                    </ul>
                    {pyq.sources?.length > 0 && (
                      <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3 space-y-1">
                        <p className="font-semibold text-text-primary">PYQ Evidence Sources</p>
                        {pyq.sources.map((src, i) => (
                          <p key={i} className="font-mono text-[11px] text-text-muted">
                            {src.document_title}
                            {src.year ? ` (${src.year})` : ""}
                            {src.page_number ? ` · p. ${src.page_number}` : ""}
                            {src.marks !== null && src.marks !== undefined ? ` · ${src.marks} marks` : ""}
                          </p>
                        ))}
                      </div>
                    )}
                    <p className="font-mono text-[10px] text-text-muted">
                      Heuristic score {Math.round(t.priority_score * 100)}/100 (
                      {t.score_breakdown.pyq_available === false
                        ? `PYQ N/A (re-weighted) · Learning ${Math.round(t.score_breakdown.learning_gap * 100)} · Prep ${Math.round(t.score_breakdown.preparation_gap * 100)} · Recency ${Math.round(t.score_breakdown.staleness * 100)}`
                        : `PYQ ${Math.round(t.score_breakdown.pyq_importance * 100)} · Learning ${Math.round(t.score_breakdown.learning_gap * 100)} · Prep ${Math.round(t.score_breakdown.preparation_gap * 100)} · Recency ${Math.round(t.score_breakdown.staleness * 100)}`}
                      ) — not an exam appearance probability.
                    </p>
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
