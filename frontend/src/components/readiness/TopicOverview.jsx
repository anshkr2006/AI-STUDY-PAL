import { m, useReducedMotion } from "framer-motion";
import { Check, ChevronDown, ChevronRight, CircleDashed, Cpu, Search, X } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { BlueprintButton, BlueprintPanel } from "../blueprint/BlueprintPrimitives";
import { isSafeInternalRoute } from "./RecommendedActionCard";

function getDisplayStatus(topic) {
  if (topic.answered_count === 0 || topic.mastery_status === "untested") {
    return "unassessed";
  }
  if (
    topic.mastery_status === "strong" &&
    topic.mastery_supported_by_distinct_evidence === false
  ) {
    return "developing";
  }
  return topic.mastery_status;
}

function StatusBadge({ topic }) {
  const status = getDisplayStatus(topic);
  const isRepeatedStrong =
    topic.mastery_status === "strong" &&
    topic.mastery_supported_by_distinct_evidence === false;

  if (status === "strong") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
        <Check className="h-3 w-3" aria-hidden="true" />
        Strong
      </span>
    );
  }
  if (status === "developing") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/30 bg-amber-500/15 px-2.5 py-0.5 text-xs font-semibold text-amber-800 dark:text-amber-300">
        <CircleDashed className="h-3 w-3" aria-hidden="true" />
        {isRepeatedStrong ? "Developing (repeated-only)" : "Developing"}
      </span>
    );
  }
  if (status === "weak") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/30 bg-rose-500/15 px-2.5 py-0.5 text-xs font-semibold text-rose-700 dark:text-rose-300">
        <X className="h-3 w-3" aria-hidden="true" />
        Weak
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-border-token bg-[var(--glass-bg-subtle)] px-2.5 py-0.5 text-xs font-medium text-text-muted">
      Unassessed
    </span>
  );
}

function formatDate(iso) {
  if (!iso) return "Never";
  try {
    return new Date(iso).toLocaleDateString();
  } catch {
    return "Unavailable";
  }
}

function formatPct(val) {
  return val === null || val === undefined ? "Not enough data" : `${val}%`;
}

function buildTopicRoute(basePath, subjectId, topicName) {
  const params = new URLSearchParams();
  if (subjectId) params.set("subject_id", String(subjectId));
  if (topicName) params.set("topic", String(topicName));
  const candidate = `${basePath}?${params.toString()}`;
  return isSafeInternalRoute(candidate) ? candidate : null;
}

function getContextualTopicActions(topic, subjectId) {
  if (!subjectId || !topic?.canonical_topic) return [];
  const actions = [];
  const status = getDisplayStatus(topic);
  const name = topic.canonical_topic;

  if (status === "weak" || status === "developing" || topic.repeated_recovery_only) {
    const route = buildTopicRoute("/dashboard/adaptive", subjectId, name);
    if (route) actions.push({ label: "Practise this topic", route, variant: "primary" });
  }
  if ((topic.unresolved_mistakes || 0) > 0) {
    const route = buildTopicRoute("/dashboard/mistakes", subjectId, name);
    if (route) actions.push({ label: "Review mistakes", route, variant: actions.length === 0 ? "primary" : "secondary" });
  }
  if (actions.length < 2 && (topic.due_cards || 0) > 0) {
    const route = buildTopicRoute("/dashboard/revision", subjectId, name);
    if (route) actions.push({ label: "Open revision", route, variant: actions.length === 0 ? "primary" : "secondary" });
  }
  if (actions.length < 2 && (topic.answered_count === 0 || status === "unassessed")) {
    const route = buildTopicRoute("/dashboard/quizzes", subjectId, name);
    if (route) actions.push({ label: "Take a quiz", route, variant: actions.length === 0 ? "primary" : "secondary" });
  }
  if (actions.length < 2 && topic.coverage_status === "missing") {
    const route = buildTopicRoute("/dashboard/materials", subjectId, name);
    if (route) actions.push({ label: "View study materials", route, variant: "secondary" });
  }
  return actions.slice(0, 2);
}

export function TopicOverview({
  subjectId = "",
  analyzed = false,
  topics = [],
  totalSyllabusTopics = 0,
  statusFilter = "all",
  onStatusFilterChange,
}) {
  const navigate = useNavigate();
  const prefersReducedMotion = useReducedMotion();
  const [search, setSearch] = useState("");
  const [showAll, setShowAll] = useState(false);
  const [expandedTopic, setExpandedTopic] = useState(null);

  const syllabusTopics = useMemo(
    () => topics.filter((t) => t.in_syllabus),
    [topics]
  );
  const outOfSyllabusTopics = useMemo(
    () => topics.filter((t) => !t.in_syllabus),
    [topics]
  );

  const filtered = useMemo(() => {
    const base =
      statusFilter === "out_of_syllabus" ? outOfSyllabusTopics : syllabusTopics;
    const q = search.trim().toLowerCase();
    return base.filter((t) => {
      if (statusFilter !== "all" && statusFilter !== "out_of_syllabus") {
        if (getDisplayStatus(t) !== statusFilter) return false;
      }
      if (q && !t.canonical_topic.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [syllabusTopics, outOfSyllabusTopics, statusFilter, search]);

  const previewLimit = 5;
  const visible = showAll ? filtered : filtered.slice(0, previewLimit);
  const hasActiveFilters = search.trim() !== "" || statusFilter !== "all";
  const countLabel =
    statusFilter === "out_of_syllabus"
      ? outOfSyllabusTopics.length
      : totalSyllabusTopics || syllabusTopics.length;

  return (
    <BlueprintPanel className="p-5 sm:p-6 space-y-4 min-w-0">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display text-lg font-bold text-text-primary">
          Topics ({countLabel})
        </h2>

        <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
          <div className="relative flex-1 min-w-[130px] sm:flex-initial">
            <Search
              className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-text-muted"
              aria-hidden="true"
            />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search topics..."
              aria-label="Search topics"
              className="bp-input h-8 w-full sm:w-48 pl-8 pr-2.5 text-xs"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => onStatusFilterChange?.(e.target.value)}
            aria-label="Filter topics by status"
            className="bp-input h-8 px-2.5 text-xs"
          >
            <option value="all">All statuses</option>
            <option value="strong">Strong</option>
            <option value="developing">Developing</option>
            <option value="weak">Weak</option>
            <option value="unassessed">Unassessed</option>
            {outOfSyllabusTopics.length > 0 && (
              <option value="out_of_syllabus">
                Out-of-syllabus ({outOfSyllabusTopics.length})
              </option>
            )}
          </select>

          {hasActiveFilters && (
            <button
              type="button"
              onClick={() => {
                setSearch("");
                onStatusFilterChange?.("all");
              }}
              className="text-xs font-semibold text-accent-text hover:underline cursor-pointer"
            >
              Clear filters
            </button>
          )}
        </div>
      </div>

      {visible.length === 0 ? (
        !analyzed && topics.length === 0 && !hasActiveFilters ? (
          <div className="rounded-xl border border-dashed border-border-token bg-[var(--glass-bg-subtle)] p-6 text-center space-y-3">
            <p className="text-sm font-semibold text-text-primary">
              No topics available yet
            </p>
            <p className="text-xs text-text-muted max-w-md mx-auto">
              Analyze your syllabus to discover the topics you need to prepare.
            </p>
            {subjectId && (
              <BlueprintButton
                variant="primary"
                size="sm"
                onClick={() => {
                  const route = buildTopicRoute("/dashboard/syllabus", subjectId, "");
                  if (route) navigate(route);
                }}
              >
                Analyze syllabus
              </BlueprintButton>
            )}
          </div>
        ) : search.trim() !== "" ? (
          <div className="rounded-xl border border-dashed border-border-token bg-[var(--glass-bg-subtle)] p-6 text-center space-y-2.5">
            <p className="text-sm font-semibold text-text-primary">
              No matching topics found
            </p>
            <p className="text-xs text-text-muted">
              No topics match &ldquo;{search.trim()}&rdquo;.
            </p>
            <BlueprintButton
              variant="secondary"
              size="sm"
              onClick={() => setSearch("")}
            >
              Clear search
            </BlueprintButton>
          </div>
        ) : (
          <div className="rounded-xl border border-dashed border-border-token bg-[var(--glass-bg-subtle)] p-6 text-center space-y-2.5">
            <p className="text-sm font-semibold text-text-primary">
              No topics match this filter.
            </p>
            <BlueprintButton
              variant="secondary"
              size="sm"
              onClick={() => onStatusFilterChange?.("all")}
            >
              Clear filter
            </BlueprintButton>
          </div>
        )
      ) : (
        <div className="overflow-hidden rounded-xl border border-border-token">
          <div className="grid grid-cols-[1fr_auto] items-center gap-3 border-b border-border-token bg-[var(--glass-bg-subtle)] px-4 py-2 text-xs font-semibold text-text-muted">
            <span>Topic</span>
            <span>Status</span>
          </div>

          <div className="divide-y divide-border-token">
            {visible.map((t) => {
              const isExpanded = expandedTopic === t.canonical_topic;
              return (
                <div key={t.canonical_topic} className="bg-[var(--surface)]">
                  <button
                    type="button"
                    aria-expanded={isExpanded}
                    onClick={() =>
                      setExpandedTopic(isExpanded ? null : t.canonical_topic)
                    }
                    className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left hover:bg-[var(--glass-bg-subtle)] transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <Cpu
                        className="h-4 w-4 shrink-0 text-text-muted"
                        aria-hidden="true"
                      />
                      <span className="truncate text-sm font-medium text-text-primary">
                        {t.canonical_topic}
                      </span>
                      {t.stale_evidence && (
                        <span className="hidden sm:inline-flex rounded-full bg-slate-500/15 px-2 py-0.5 text-[10px] font-medium text-text-muted">
                          Stale (&gt;14d)
                        </span>
                      )}
                    </span>

                    <span className="flex items-center gap-2 shrink-0">
                      <StatusBadge topic={t} />
                      {isExpanded ? (
                        <ChevronDown className="h-4 w-4 text-text-muted" aria-hidden="true" />
                      ) : (
                        <ChevronRight className="h-4 w-4 text-text-muted" aria-hidden="true" />
                      )}
                    </span>
                  </button>

                  {isExpanded && (() => {
                    const topicActions = getContextualTopicActions(t, subjectId);
                    const isUncorroboratedStrong =
                      t.mastery_status === "strong" &&
                      t.mastery_supported_by_distinct_evidence === false;
                    const isRepeatedOnly =
                      Boolean(t.repeated_recovery_only) || isUncorroboratedStrong;
                    const isLimitedEvidence =
                      !isRepeatedOnly &&
                      (t.evidence_sufficiency === "limited" ||
                        ((t.distinct_answered_question_count || 0) > 0 &&
                          (t.distinct_answered_question_count || 0) < 3));
                    const isNoAnswered = (t.answered_count ?? 0) === 0;

                    return (
                      <m.div
                        initial={prefersReducedMotion ? false : { opacity: 0 }}
                        animate={{ opacity: 1 }}
                        transition={{ duration: 0.15 }}
                        className="border-t border-border-token bg-[var(--glass-bg-subtle)] px-4 py-4 text-xs space-y-4"
                      >
                        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                          {/* PRACTICE PERFORMANCE */}
                          <div className="space-y-1.5">
                            <p className="text-[10px] font-semibold uppercase tracking-wider text-text-muted">
                              Practice Performance
                            </p>
                            <div className="space-y-1">
                              <div className="flex justify-between gap-2">
                                <span className="text-text-muted">Overall practice accuracy</span>
                                <span className="font-mono font-semibold text-text-primary">
                                  {formatPct(t.accuracy_percent)}
                                </span>
                              </div>
                              <div className="flex justify-between gap-2">
                                <span className="text-text-muted">Accuracy on answered questions</span>
                                <span className="font-mono font-semibold text-text-primary">
                                  {formatPct(t.answered_accuracy_percent)}
                                </span>
                              </div>
                              <div className="flex justify-between gap-2">
                                <span className="text-text-muted">Correct answers</span>
                                <span className="font-mono font-semibold text-text-primary">
                                  {t.correct_count === null || t.correct_count === undefined
                                    ? "Not enough data"
                                    : t.correct_count}
                                </span>
                              </div>
                              <div className="flex justify-between gap-2">
                                <span className="text-text-muted">Questions answered</span>
                                <span className="font-mono font-semibold text-text-primary">
                                  {t.answered_count === null || t.answered_count === undefined
                                    ? "Not enough data"
                                    : t.answered_count === 0
                                    ? "No questions answered yet"
                                    : t.answered_count}
                                </span>
                              </div>
                            </div>
                          </div>

                          {/* EVIDENCE QUALITY */}
                          <div className="space-y-1.5">
                            <p className="text-[10px] font-semibold uppercase tracking-wider text-text-muted">
                              Evidence Quality
                            </p>
                            <div className="space-y-1">
                              <div className="flex justify-between gap-2">
                                <span className="text-text-muted">Different questions answered</span>
                                <span className="font-mono font-semibold text-text-primary">
                                  {t.distinct_answered_question_count ?? 0}
                                </span>
                              </div>
                              <div className="flex justify-between gap-2">
                                <span className="text-text-muted">First-attempt accuracy</span>
                                <span className="font-mono font-semibold text-text-primary">
                                  {formatPct(t.first_response_accuracy_percent)}
                                </span>
                              </div>
                              <div className="flex justify-between gap-2">
                                <span className="text-text-muted">Repeated attempts</span>
                                <span className="font-mono font-semibold text-text-primary">
                                  {t.repeated_answered_exposure_count ?? "Not enough data"}
                                </span>
                              </div>
                              <div className="flex justify-between gap-2">
                                <span className="text-text-muted">Evidence available</span>
                                <span className="font-medium text-text-primary capitalize">
                                  {t.evidence_sufficiency === "none" || !t.evidence_sufficiency
                                    ? "Not enough data"
                                    : String(t.evidence_sufficiency).replace(/_/g, " ")}
                                </span>
                              </div>
                            </div>
                          </div>

                          {/* REVIEW AND RETENTION */}
                          <div className="space-y-1.5">
                            <p className="text-[10px] font-semibold uppercase tracking-wider text-text-muted">
                              Review and Retention
                            </p>
                            <div className="space-y-1">
                              <div className="flex justify-between gap-2">
                                <span className="text-text-muted">Unresolved mistakes</span>
                                <span className="font-mono font-semibold text-text-primary">
                                  {t.unresolved_mistakes ?? 0}
                                </span>
                              </div>
                              <div className="flex justify-between gap-2">
                                <span className="text-text-muted">Revision due</span>
                                <span className="font-mono font-semibold text-text-primary">
                                  {t.due_cards ?? 0}
                                </span>
                              </div>
                              <div className="flex justify-between gap-2">
                                <span className="text-text-muted">Last practised</span>
                                <span className="font-medium text-text-primary">
                                  {formatDate(t.last_practice_at)}
                                </span>
                              </div>
                              <div className="flex justify-between gap-2">
                                <span className="text-text-muted">Stale evidence status</span>
                                <span className="font-medium text-text-primary">
                                  {t.stale_evidence ? "Stale (>14d)" : "Current"}
                                </span>
                              </div>
                            </div>
                          </div>
                        </div>

                        {isRepeatedOnly && (
                          <p className="text-[11px] text-amber-700 dark:text-amber-300 leading-relaxed">
                            You&rsquo;ve answered this question several times. Try different questions to demonstrate your understanding.
                            {isUncorroboratedStrong
                              ? " Historical accuracy is high, but it is based on repeated attempts rather than distinct questions."
                              : ""}
                          </p>
                        )}
                        {isLimitedEvidence && (
                          <p className="text-[11px] text-text-muted leading-relaxed">
                            Answer more different questions to build a clearer picture of your understanding.
                          </p>
                        )}
                        {isNoAnswered && (
                          <p className="text-[11px] text-text-muted leading-relaxed">
                            No questions answered yet.
                          </p>
                        )}
                        {t.aggregate_only_presented_count > 0 && (
                          <p className="text-[11px] text-text-muted">
                            Includes {t.aggregate_only_presented_count} aggregate-only historical question(s) without individual response details.
                          </p>
                        )}

                        {topicActions.length > 0 && (
                          <div className="flex flex-wrap items-center gap-2 pt-1">
                            {topicActions.map((act) => (
                              <BlueprintButton
                                key={act.label}
                                variant={act.variant}
                                size="sm"
                                onClick={() => navigate(act.route)}
                              >
                                {act.label}
                              </BlueprintButton>
                            ))}
                          </div>
                        )}
                      </m.div>
                    );
                  })()}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {filtered.length > previewLimit && (
        <button
          type="button"
          onClick={() => setShowAll((prev) => !prev)}
          className="text-xs font-semibold text-accent-text hover:underline cursor-pointer"
        >
          {showAll
            ? "Show fewer topics"
            : `View all topics (${filtered.length})`}
        </button>
      )}
    </BlueprintPanel>
  );
}
