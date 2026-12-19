import { X } from "lucide-react";
import { Badge, GlassButton, GlassModal, Skeleton } from "../ui";

export function SubjectDetailsModal({
  subject,
  isLoading,
  error,
  onClose,
  onEdit,
  onDelete,
}) {
  const isOpen = Boolean(subject || isLoading || error);
  const formatDate = (iso) =>
    iso
      ? new Date(iso).toLocaleString(undefined, {
          year: "numeric",
          month: "short",
          day: "numeric",
          hour: "2-digit",
          minute: "2-digit",
        })
      : "—";

  return (
    <GlassModal open={isOpen} onClose={onClose} title="Subject Details" maxWidth="max-w-lg">
      <div className="flex items-start justify-between gap-4 border-b border-border-token pb-4">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-accent">
            Subject Details
          </p>
          <h2 id="subject-details-title" className="mt-1 truncate font-display text-lg font-bold text-text-primary">
            {isLoading ? "Loading subject..." : subject?.name || "Subject"}
          </h2>
        </div>

        <button
          type="button"
          onClick={onClose}
          aria-label="Close details"
          className="rounded-lg p-1.5 text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary cursor-pointer"
        >
          <X className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>

      {isLoading ? (
        <div className="mt-5 space-y-3">
          <Skeleton className="h-8 w-1/2 rounded-xl" />
          <Skeleton className="h-24 w-full rounded-2xl" />
        </div>
      ) : error ? (
        <div
          role="alert"
          className="mt-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-400"
        >
          {error}
        </div>
      ) : subject ? (
        <div className="mt-5 space-y-4">
          <div className="flex flex-wrap gap-2">
            <Badge tone="accent">Code: {subject.subject_code || "Not set"}</Badge>
            <Badge tone="neutral">Semester: {subject.semester || "Not set"}</Badge>
          </div>

          <div className="rounded-2xl border border-border-token bg-[var(--glass-bg-subtle)] p-4">
            <p className="text-xs font-medium text-text-muted">Description</p>
            <p className="mt-1.5 text-sm leading-relaxed text-text-primary whitespace-pre-wrap">
              {subject.description || "No description provided for this subject."}
            </p>
          </div>

          <div className="grid grid-cols-1 gap-3 text-xs text-text-muted sm:grid-cols-2">
            <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3">
              <p>Created</p>
              <p className="mt-0.5 font-medium text-text-primary">{formatDate(subject.created_at)}</p>
            </div>
            <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3">
              <p>Last Updated</p>
              <p className="mt-0.5 font-medium text-text-primary">{formatDate(subject.updated_at)}</p>
            </div>
          </div>

          <div className="flex items-center justify-end gap-3 border-t border-border-token pt-4">
            <GlassButton
              variant="danger"
              size="sm"
              onClick={() => {
                onClose();
                onDelete(subject);
              }}
            >
              Delete
            </GlassButton>
            <GlassButton
              variant="primary"
              size="sm"
              onClick={() => {
                onClose();
                onEdit(subject);
              }}
            >
              Edit Subject
            </GlassButton>
          </div>
        </div>
      ) : null}
    </GlassModal>
  );
}
