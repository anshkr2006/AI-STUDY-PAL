import { Target } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { BlueprintButton, BlueprintPanel } from "../blueprint/BlueprintPrimitives";

const ALLOWED_ROUTE_PREFIXES = [
  "/dashboard/materials",
  "/dashboard/syllabus",
  "/dashboard/mistakes",
  "/dashboard/revision",
  "/dashboard/adaptive",
  "/dashboard/quizzes",
  "/dashboard/mock-exams",
  "/dashboard/planner",
];

export function isSafeInternalRoute(route) {
  if (!route || typeof route !== "string") return false;
  if (!route.startsWith("/dashboard/")) return false;
  if (route.startsWith("//") || route.includes("://")) return false;
  const pathOnly = route.split("?")[0];
  return ALLOWED_ROUTE_PREFIXES.includes(pathOnly);
}

export function RecommendedActionCard({ action }) {
  const navigate = useNavigate();

  if (!action) {
    return (
      <BlueprintPanel className="p-6 flex flex-col gap-3 lg:self-start">
        <div className="space-y-2">
          <div className="flex items-center gap-2.5">
            <span
              aria-hidden="true"
              className="flex h-7 w-7 items-center justify-center rounded-full border border-[var(--accent-warm)]/30 bg-[var(--accent-warm)]/10 text-[var(--accent-warm)]"
            >
              <Target className="h-4 w-4" />
            </span>
            <h3 className="font-display text-base font-bold text-text-primary">
              Next Action
            </h3>
          </div>
          <p className="text-sm text-text-muted leading-relaxed">
            No immediate action required. Continue regular revision or take a timed mock exam when ready.
          </p>
        </div>
      </BlueprintPanel>
    );
  }

  const safeRoute = isSafeInternalRoute(action.route) ? action.route : null;
  const heading = action.topic || action.label || "Recommended Step";

  return (
    <BlueprintPanel className="p-5 sm:p-6 flex flex-col gap-4 lg:self-start min-w-0">
      <div className="space-y-2.5">
        <div className="flex items-center gap-2.5">
          <span
            aria-hidden="true"
            className="flex h-7 w-7 items-center justify-center rounded-full border border-[var(--accent-warm)]/35 bg-[var(--accent-warm)]/10 text-[var(--accent-warm)]"
          >
            <Target className="h-4 w-4" />
          </span>
          <h3 className="font-display text-base font-bold text-text-primary">
            Next Action
          </h3>
        </div>

        <div className="space-y-1.5">
          <p className="font-display text-lg font-bold text-text-primary leading-snug">
            {heading}
          </p>
          {action.reason && (
            <p className="text-sm text-text-muted leading-relaxed">
              <span className="font-medium text-text-secondary">Reason:</span>{" "}
              {action.reason}
            </p>
          )}
        </div>
      </div>

      <div className="min-w-0">
        {safeRoute ? (
          <BlueprintButton
            variant="primary"
            size="md"
            className="w-full whitespace-normal text-center leading-snug"
            onClick={() => navigate(safeRoute)}
          >
            {action.label || "Open"}
          </BlueprintButton>
        ) : (
          <p className="text-xs text-text-muted">
            Destination route unavailable.
          </p>
        )}
      </div>
    </BlueprintPanel>
  );
}
