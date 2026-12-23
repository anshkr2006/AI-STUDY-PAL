import { ChevronDown } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { getReadinessOverview } from "../../api/readiness";
import { listSubjects } from "../../api/subjects";
import { BlueprintButton, BlueprintPanel } from "../blueprint/BlueprintPrimitives";
import { NewtonCradleLoader } from "../ui/NewtonCradleLoader";
import { AssessmentRing } from "./AssessmentRing";
import { LearningInsights } from "./LearningInsights";
import { LearningTrends } from "./LearningTrends";
import { MasteryBreakdown } from "./MasteryBreakdown";
import { MistakeRecovery } from "./MistakeRecovery";
import { MockPerformanceSummary } from "./MockPerformanceSummary";
import { RecommendedActionCard } from "./RecommendedActionCard";
import { TopicOverview } from "./TopicOverview";

const VALID_STATUS_FILTERS = new Set([
  "all",
  "strong",
  "developing",
  "weak",
  "unassessed",
  "out_of_syllabus",
]);

export function ReadinessSection() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const urlSubjectId = (searchParams.get("subject_id") || "").trim();
  const rawUrlStatus = (searchParams.get("status") || "").trim();
  const initialStatus = VALID_STATUS_FILTERS.has(rawUrlStatus) ? rawUrlStatus : "all";

  const [subjects, setSubjects] = useState([]);
  const [subjectsLoading, setSubjectsLoading] = useState(true);
  const [subjectsError, setSubjectsError] = useState("");

  const [selectedSubjectId, setSelectedSubjectId] = useState("");
  const [invalidUrlSubject, setInvalidUrlSubject] = useState(false);

  const [readiness, setReadiness] = useState(null);
  const [readinessLoading, setReadinessLoading] = useState(false);
  const [readinessError, setReadinessError] = useState("");

  const [statusFilter, setStatusFilter] = useState(initialStatus);
  const manualSelectionRef = useRef(false);
  const requestSeqRef = useRef(0);

  const loadSubjects = useCallback(async () => {
    setSubjectsLoading(true);
    setSubjectsError("");
    try {
      const data = await listSubjects();
      const items = data.subjects || [];
      setSubjects(items);
    } catch (err) {
      setSubjectsError(
        err instanceof Error ? err.message : "Failed to load subjects."
      );
    } finally {
      setSubjectsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSubjects();
  }, [loadSubjects]);

  // Resolve URL subject_id or default subject strictly after owned subjects load
  useEffect(() => {
    if (subjectsLoading) return;
    if (subjects.length === 0) {
      setSelectedSubjectId("");
      setInvalidUrlSubject(Boolean(urlSubjectId));
      return;
    }

    if (urlSubjectId && !manualSelectionRef.current) {
      const match = subjects.find((s) => String(s.id) === urlSubjectId);
      if (match) {
        setInvalidUrlSubject(false);
        setSelectedSubjectId(String(match.id));
      } else {
        setInvalidUrlSubject(true);
        setSelectedSubjectId("");
      }
      return;
    }

    if (!selectedSubjectId && !invalidUrlSubject) {
      setSelectedSubjectId(String(subjects[0].id));
    }
  }, [subjectsLoading, subjects, urlSubjectId, selectedSubjectId, invalidUrlSubject]);

  const fetchReadiness = useCallback(async (sid) => {
    if (!sid) {
      setReadiness(null);
      return;
    }
    const seq = ++requestSeqRef.current;
    const controller = new AbortController();
    setReadinessLoading(true);
    setReadinessError("");
    try {
      const data = await getReadinessOverview(sid, { signal: controller.signal });
      if (requestSeqRef.current === seq) {
        setReadiness(data);
      }
    } catch (err) {
      if (err?.name === "AbortError") return;
      if (requestSeqRef.current === seq) {
        setReadinessError(
          err instanceof Error ? err.message : "Failed to load exam readiness."
        );
        setReadiness(null);
      }
    } finally {
      if (requestSeqRef.current === seq) {
        setReadinessLoading(false);
      }
    }
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!selectedSubjectId) {
      setReadiness(null);
      return undefined;
    }
    const seq = ++requestSeqRef.current;
    const controller = new AbortController();
    setReadinessLoading(true);
    setReadinessError("");

    getReadinessOverview(selectedSubjectId, { signal: controller.signal })
      .then((data) => {
        if (requestSeqRef.current === seq) {
          setReadiness(data);
        }
      })
      .catch((err) => {
        if (err?.name === "AbortError") return;
        if (requestSeqRef.current === seq) {
          setReadinessError(
            err instanceof Error ? err.message : "Failed to load exam readiness."
          );
          setReadiness(null);
        }
      })
      .finally(() => {
        if (requestSeqRef.current === seq) {
          setReadinessLoading(false);
        }
      });

    return () => controller.abort();
  }, [selectedSubjectId]);

  const handleSubjectChange = (newId) => {
    manualSelectionRef.current = true;
    setInvalidUrlSubject(false);
    setSelectedSubjectId(newId);
    setStatusFilter("all");
    setSearchParams(newId ? { subject_id: newId } : {}, { replace: true });
  };

  const handleStatusFilterChange = (nextStatus) => {
    const safeStatus = VALID_STATUS_FILTERS.has(nextStatus) ? nextStatus : "all";
    setStatusFilter(safeStatus);
    if (selectedSubjectId) {
      const nextParams = { subject_id: selectedSubjectId };
      if (safeStatus !== "all") nextParams.status = safeStatus;
      setSearchParams(nextParams, { replace: true });
    }
  };

  if (subjectsLoading) {
    return (
      <BlueprintPanel className="p-10">
        <NewtonCradleLoader
          size="md"
          label="Loading your subjects..."
          description="Preparing exam readiness evidence."
        />
      </BlueprintPanel>
    );
  }

  if (subjectsError) {
    return (
      <BlueprintPanel className="p-6 space-y-3">
        <p className="text-sm font-semibold text-rose-600 dark:text-rose-400">
          {subjectsError}
        </p>
        <BlueprintButton variant="secondary" size="sm" onClick={loadSubjects}>
          Retry
        </BlueprintButton>
      </BlueprintPanel>
    );
  }

  if (subjects.length === 0) {
    return (
      <BlueprintPanel className="p-8 text-center space-y-3">
        <h2 className="font-display text-xl font-bold text-text-primary">
          Exam Readiness
        </h2>
        <p className="text-sm text-text-muted max-w-md mx-auto">
          Add your first subject in My Subjects to track syllabus coverage, topic mastery, and exam readiness evidence.
        </p>
        <BlueprintButton
          variant="primary"
          size="sm"
          onClick={() => navigate("/dashboard/subjects")}
        >
          Go to My Subjects
        </BlueprintButton>
      </BlueprintPanel>
    );
  }

  const activeSubject = subjects.find((s) => String(s.id) === selectedSubjectId);

  return (
    <div className="space-y-6 min-w-0">
      {/* SECTION A — SUBJECT SELECTION PANEL */}
      <BlueprintPanel className="p-5 sm:p-6 space-y-4 min-w-0">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-display text-xl font-bold text-text-primary">
              Exam Readiness
            </h1>
            {activeSubject?.subject_code && (
              <span className="rounded-md border border-accent/25 bg-accent-soft px-2 py-0.5 font-mono text-xs font-semibold text-accent-text">
                {activeSubject.subject_code}
              </span>
            )}
          </div>
          <p className="text-sm text-text-muted">
            Check your preparation for the selected subject and focus on what needs attention.
          </p>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:gap-4">
          <label
            htmlFor="readiness-subject-select"
            className="text-xs font-semibold uppercase tracking-wider text-text-muted shrink-0"
          >
            Subject
          </label>
          <div className="relative w-full min-w-0 rounded-xl border border-border-token bg-[var(--surface)] px-3.5 py-2.5 focus-within:ring-2 focus-within:ring-accent">
            <div className="flex items-center justify-between gap-2 pointer-events-none">
              <span
                data-testid="selected-subject-fullname"
                className="text-sm font-medium text-text-primary leading-snug break-words"
              >
                {activeSubject?.name || "Select an owned subject..."}
              </span>
              <ChevronDown className="h-4 w-4 shrink-0 text-text-muted" aria-hidden="true" />
            </div>
            <select
              id="readiness-subject-select"
              value={selectedSubjectId}
              onChange={(e) => handleSubjectChange(e.target.value)}
              className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
            >
              {invalidUrlSubject && (
                <option value="" disabled>
                  Select an owned subject...
                </option>
              )}
              {subjects.map((s) => (
                <option key={s.id} value={String(s.id)}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>
        </div>

        <details className="text-xs text-text-muted">
          <summary className="cursor-pointer font-semibold text-text-secondary hover:text-text-primary">
            How this works
          </summary>
          <div className="mt-2 grid gap-2 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3 sm:grid-cols-2">
            <p>
              <span className="font-semibold text-text-primary">Topics assessed:</span>{" "}
              Measures how many syllabus topics have at least one answered practice question (separate from notes coverage).
            </p>
            <p>
              <span className="font-semibold text-text-primary">Accuracy metrics:</span>{" "}
              Overall practice accuracy includes skipped questions; accuracy on answered questions and first-attempt accuracy focus on completed answers.
            </p>
          </div>
        </details>
      </BlueprintPanel>

      {invalidUrlSubject && (
        <BlueprintPanel className="p-6 space-y-3">
          <p className="text-sm font-semibold text-text-primary">
            Selected subject is unavailable
          </p>
          <p className="text-xs text-text-muted">
            The requested subject could not be found in your account. Choose one of your enrolled subjects above.
          </p>
        </BlueprintPanel>
      )}

      {readinessLoading && (
        <BlueprintPanel className="p-10">
          <NewtonCradleLoader
            size="md"
            label="Aggregating academic evidence..."
            description="Checking syllabus breadth, practice history, mistakes, and mock results."
          />
        </BlueprintPanel>
      )}

      {!readinessLoading && readinessError && (
        <BlueprintPanel className="p-6 space-y-3">
          <p className="text-sm font-semibold text-rose-600 dark:text-rose-400">
            {readinessError}
          </p>
          <BlueprintButton
            variant="secondary"
            size="sm"
            onClick={() => fetchReadiness(selectedSubjectId)}
          >
            Retry
          </BlueprintButton>
        </BlueprintPanel>
      )}

      {!readinessLoading && !readinessError && readiness && (
        <>
          {/* SECTION B — MAIN ACADEMIC OVERVIEW */}
          <BlueprintPanel className="p-5 sm:p-6 min-w-0">
            <div className="grid grid-cols-1 gap-6 md:grid-cols-[minmax(230px,0.9fr)_1px_minmax(0,1.3fr)] md:items-center min-w-0">
              <AssessmentRing
                assessed={readiness.assessment_breadth?.assessed_syllabus_topics ?? 0}
                total={readiness.assessment_breadth?.total_syllabus_topics ?? 0}
                percent={readiness.assessment_breadth?.assessed_percent ?? null}
                analyzed={Boolean(readiness.syllabus_coverage?.analyzed)}
                subjectKey={selectedSubjectId}
              />

              <div
                aria-hidden="true"
                className="hidden md:block h-full w-px bg-border-token"
              />

              <MasteryBreakdown
                topics={readiness.topic_mastery?.topics || []}
                totalSyllabusTopics={
                  readiness.assessment_breadth?.total_syllabus_topics ?? 0
                }
                activeFilter={statusFilter}
                onSelectFilter={handleStatusFilterChange}
              />
            </div>
          </BlueprintPanel>

          {/* SECTION C — TOPICS (65%) & NEXT ACTION (35%) */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1.85fr)_minmax(280px,1fr)] lg:items-start min-w-0">
            <TopicOverview
              subjectId={selectedSubjectId}
              analyzed={Boolean(readiness.syllabus_coverage?.analyzed)}
              topics={readiness.topic_mastery?.topics || []}
              totalSyllabusTopics={
                readiness.assessment_breadth?.total_syllabus_topics ?? 0
              }
              statusFilter={statusFilter}
              onStatusFilterChange={handleStatusFilterChange}
            />
            <RecommendedActionCard action={readiness.recommended_action} />
          </div>

          {/* SECTION D — LEARNING INTELLIGENCE */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2 min-w-0">
            <LearningInsights insights={readiness.learning_insights || []} />
            <LearningTrends trends={readiness.learning_trends} />
          </div>

          {/* SECTION E — REVISION AND MOCK PERFORMANCE */}
          <MistakeRecovery
            subjectId={selectedSubjectId}
            mistakes={readiness.mistakes_summary}
            revision={readiness.revision_summary}
          />
          <MockPerformanceSummary
            subjectId={selectedSubjectId}
            mockSummary={readiness.mock_exams_summary}
          />
        </>
      )}
    </div>
  );
}
