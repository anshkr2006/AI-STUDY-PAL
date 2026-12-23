import { useNavigate } from "react-router-dom";
import { BlueprintButton, BlueprintPanel } from "../blueprint/BlueprintPrimitives";

export function MistakeRecovery({ subjectId, mistakes, revision }) {
  const navigate = useNavigate();
  const m = mistakes || { total: 0, unresolved: 0, improving: 0, resolved: 0, repeated: 0 };
  const r = revision || { total_cards: 0, due_cards: 0, overdue_cards: 0, due_today_cards: 0 };
  const sidParam = subjectId ? `?subject_id=${encodeURIComponent(subjectId)}` : "";

  return (
    <BlueprintPanel className="p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-display text-base font-bold text-text-primary">
            Mistake Recovery &amp; Spaced Revision
          </h3>
          <p className="text-xs text-text-muted">
            Review your mistakes and stay on top of revision.
          </p>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        {/* Mistakes */}
        <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-text-muted">
              Mistake Notebook
            </span>
            <BlueprintButton
              variant="secondary"
              size="sm"
              onClick={() => navigate(`/dashboard/mistakes${sidParam}`)}
            >
              Open Mistakes
            </BlueprintButton>
          </div>

          {m.total === 0 ? (
            <p className="text-xs text-text-muted">No recorded mistakes for this subject yet.</p>
          ) : (
            <>
              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="rounded-lg border border-border-token bg-[var(--surface)] p-2">
                  <p className="font-display text-lg font-bold tabular-nums text-rose-600 dark:text-rose-400">
                    {m.unresolved}
                  </p>
                  <p className="text-[11px] text-text-muted">Unresolved</p>
                </div>
                <div className="rounded-lg border border-border-token bg-[var(--surface)] p-2">
                  <p className="font-display text-lg font-bold tabular-nums text-amber-600 dark:text-amber-400">
                    {m.improving}
                  </p>
                  <p className="text-[11px] text-text-muted">Improving</p>
                </div>
                <div className="rounded-lg border border-border-token bg-[var(--surface)] p-2">
                  <p className="font-display text-lg font-bold tabular-nums text-emerald-600 dark:text-emerald-400">
                    {m.resolved}
                  </p>
                  <p className="text-[11px] text-text-muted">Resolved</p>
                </div>
              </div>
              <p className="text-[11px] text-text-muted">
                {m.total} unique {m.total === 1 ? "mistake" : "mistakes"} total &middot; {m.repeated} repeated (2+ misses, overlapping with lifecycle states above).
              </p>
            </>
          )}
        </div>

        {/* Revision */}
        <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-text-muted">
              Smart Revision
            </span>
            <BlueprintButton
              variant="secondary"
              size="sm"
              onClick={() => navigate(`/dashboard/revision${sidParam}`)}
            >
              Open Revision
            </BlueprintButton>
          </div>

          {r.total_cards === 0 ? (
            <p className="text-xs text-text-muted">No flashcards created for this subject yet.</p>
          ) : (
            <>
              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="rounded-lg border border-border-token bg-[var(--surface)] p-2">
                  <p className="font-display text-lg font-bold tabular-nums text-rose-600 dark:text-rose-400">
                    {r.overdue_cards}
                  </p>
                  <p className="text-[11px] text-text-muted">Overdue</p>
                </div>
                <div className="rounded-lg border border-border-token bg-[var(--surface)] p-2">
                  <p className="font-display text-lg font-bold tabular-nums text-accent-text">
                    {r.due_today_cards}
                  </p>
                  <p className="text-[11px] text-text-muted">Due today</p>
                </div>
                <div className="rounded-lg border border-border-token bg-[var(--surface)] p-2">
                  <p className="font-display text-lg font-bold tabular-nums text-text-primary">
                    {r.total_cards}
                  </p>
                  <p className="text-[11px] text-text-muted">Total cards</p>
                </div>
              </div>
              <p className="text-[11px] text-text-muted">
                Total due now: {r.due_cards} ({r.overdue_cards} overdue + {r.due_today_cards} due today).
              </p>
            </>
          )}
        </div>
      </div>
    </BlueprintPanel>
  );
}
