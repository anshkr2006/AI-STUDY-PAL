import { Compass, FolderUp, Upload } from "lucide-react";
import { BlueprintButton, BlueprintPanel } from "../blueprint/BlueprintPrimitives";

export function GuestWorkspaceCard({
  dismissed,
  onContinueExploring,
  onUploadMaterials,
}) {
  if (dismissed) {
    return null;
  }

  return (
    <BlueprintPanel
      data-testid="guest-workspace-card"
      className="mb-5 p-4 sm:p-5 border-indigo-500/25"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
          How would you like to explore?
        </h2>
        <span className="text-[11px] text-text-muted">
          Switch anytime without losing progress · Sample &amp; personal data stay separate
        </span>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <div className="flex flex-col justify-between gap-3 rounded-xl border border-indigo-500/25 bg-indigo-500/[0.04] p-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2">
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-[#073DF3]/12 text-accent-text">
                <Compass className="h-4 w-4" aria-hidden="true" />
              </span>
              <h3 className="font-display text-sm font-bold text-text-primary">
                Explore Sample Workspace
              </h3>
            </div>
            <p className="text-xs text-text-muted leading-relaxed">
              Explore preloaded subjects, notes, quizzes and insights.
            </p>
          </div>
          <div>
            <BlueprintButton
              variant="secondary"
              size="sm"
              onClick={onContinueExploring}
            >
              Continue Exploring
            </BlueprintButton>
          </div>
        </div>

        <div className="flex flex-col justify-between gap-3 rounded-xl border border-teal-500/30 bg-teal-500/[0.05] p-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2">
              <span
                style={{ color: "#FFFFFF" }}
                className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-[#0F766E]"
              >
                <FolderUp className="h-4 w-4" aria-hidden="true" />
              </span>
              <h3 className="font-display text-sm font-bold text-text-primary">
                Try Your Own Materials
              </h3>
            </div>
            <p className="text-xs text-text-muted leading-relaxed">
              Upload your syllabus, lecture notes or previous-year papers.
            </p>
          </div>
          <div>
            <BlueprintButton
              variant="primary"
              size="sm"
              onClick={onUploadMaterials}
            >
              <Upload className="h-3.5 w-3.5" aria-hidden="true" />
              Upload Materials
            </BlueprintButton>
          </div>
        </div>
      </div>
    </BlueprintPanel>
  );
}
