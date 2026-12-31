import { Compass, FolderUp, Sparkles, Upload } from "lucide-react";
import { BlueprintButton, BlueprintPanel } from "../blueprint/BlueprintPrimitives";

export function GuestWorkspaceCard({
  dismissed,
  workspaceMode,
  onContinueExploring,
  onUploadMaterials,
  onSwitchWorkspace,
}) {
  if (dismissed) {
    return (
      <div
        data-testid="guest-workspace-switcher"
        className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] px-3.5 py-2 text-xs"
      >
        <div className="flex items-center gap-2 text-text-muted">
          <Sparkles className="h-3.5 w-3.5 text-accent-text shrink-0" aria-hidden="true" />
          <span>
            Active workspace:{" "}
            <strong className="text-text-primary">
              {workspaceMode === "personal" ? "Personal Materials" : "Sample Workspace"}
            </strong>
          </span>
        </div>
        <div className="inline-flex items-center rounded-lg border border-border-token bg-[var(--glass-bg)] p-0.5">
          <button
            type="button"
            onClick={() => onSwitchWorkspace?.("sample")}
            aria-pressed={workspaceMode === "sample"}
            className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition cursor-pointer ${
              workspaceMode === "sample"
                ? "bg-[#073DF3] text-white shadow-sm"
                : "text-text-muted hover:text-text-primary"
            }`}
          >
            Sample Workspace
          </button>
          <button
            type="button"
            onClick={() => onSwitchWorkspace?.("personal")}
            aria-pressed={workspaceMode === "personal"}
            className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition cursor-pointer ${
              workspaceMode === "personal"
                ? "bg-[#073DF3] text-white shadow-sm"
                : "text-text-muted hover:text-text-primary"
            }`}
          >
            Try Your Own Materials
          </button>
        </div>
      </div>
    );
  }

  return (
    <BlueprintPanel
      data-testid="guest-workspace-card"
      className="mb-5 p-4 sm:p-5 border-[#073DF3]/25"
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
        <div className="flex flex-col justify-between gap-3 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4">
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

        <div className="flex flex-col justify-between gap-3 rounded-xl border border-[#073DF3]/30 bg-[#073DF3]/[0.04] p-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2">
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-[#073DF3] text-white">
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
