import { useNavigate } from "react-router-dom";
import { BlueprintButton, BlueprintPanel } from "../blueprint/BlueprintPrimitives";

function selectFeaturedSubject(subjectProgress) {
  let best = subjectProgress[0];
  let bestScore = -1;
  for (const s of subjectProgress) {
    const hasQuiz = s.quiz_accuracy !== null && s.quiz_accuracy !== undefined ? 4 : 0;
    const hasSyl = s.syllabus_coverage !== null && s.syllabus_coverage !== undefined ? 2 : 0;
    const hasDocs = (s.document_count || 0) > 0 ? 1 : 0;
    const score = hasQuiz + hasSyl + hasDocs;
    if (score > bestScore) {
      bestScore = score;
      best = s;
    }
  }
  return best;
}

/**
 * Compact Dashboard summary card for AnalyticsOverview (zero extra per-subject fetches).
 */
export function ReadinessSummaryCard({ subjectProgress = [] }) {
  const navigate = useNavigate();
  if (!Array.isArray(subjectProgress) || subjectProgress.length === 0) return null;

  const primary = selectFeaturedSubject(subjectProgress);
  const extraCount = subjectProgress.length - 1;
  const covLabel =
    primary.syllabus_coverage !== null && primary.syllabus_coverage !== undefined
      ? `Notes coverage: ${primary.syllabus_coverage}%`
      : "Syllabus not analyzed";
  const quizLabel =
    primary.quiz_accuracy !== null && primary.quiz_accuracy !== undefined
      ? `Quiz-only accuracy: ${primary.quiz_accuracy}%`
      : "No quizzes completed";

  return (
    <BlueprintPanel className="p-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="space-y-1 min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-accent-text">
            Exam Readiness
          </p>
          <span className="text-[10px] font-medium text-text-muted">
            Subject snapshot{extraCount > 0 ? ` · +${extraCount} more` : ""}
          </span>
        </div>
        <p className="text-sm font-semibold text-text-primary truncate">
          {primary.name}
          {primary.subject_code ? (
            <span className="ml-2 font-mono text-xs font-normal text-text-muted">
              {primary.subject_code}
            </span>
          ) : null}
        </p>
        <p className="text-xs text-text-muted">
          {covLabel} &middot; {quizLabel}
        </p>
      </div>
      <BlueprintButton
        variant="primary"
        size="sm"
        onClick={() =>
          navigate(`/dashboard/readiness?subject_id=${encodeURIComponent(primary.id)}`)
        }
      >
        View Exam Readiness
      </BlueprintButton>
    </BlueprintPanel>
  );
}
