import { useEffect } from "react";

export function SubjectDetailsModal({
  subject,
  isLoading,
  error,
  onClose,
  onEdit,
  onDelete,
}) {
  useEffect(() => {
    if (!subject && !isLoading && !error) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [subject, isLoading, error, onClose]);

  if (!subject && !isLoading && !error) return null;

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
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="fixed inset-0 bg-slate-950/80 backdrop-blur-xs"
        onClick={onClose}
        aria-hidden="true"
      />

      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="subject-details-title"
        className="relative z-10 w-full max-w-lg rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl"
      >
        <div className="flex items-start justify-between gap-4 border-b border-slate-800 pb-4">
          <div className="min-w-0">
            <p className="text-xs font-medium uppercase tracking-wider text-indigo-400">
              Subject Details
            </p>
            <h2
              id="subject-details-title"
              className="mt-1 truncate text-lg font-semibold text-white"
            >
              {isLoading ? "Loading subject..." : subject?.name || "Subject"}
            </h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close details"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-100 cursor-pointer"
          >
            <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>

        {isLoading ? (
          <div className="flex items-center gap-3 py-8 text-sm text-slate-300">
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-indigo-400 border-t-transparent" />
            <span>Loading subject details...</span>
          </div>
        ) : error ? (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300"
          >
            {error}
          </div>
        ) : (
          <div className="mt-5 space-y-4">
            <div className="flex flex-wrap gap-2">
              <span className="rounded-md border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-1 text-xs font-medium text-indigo-300">
                Code: {subject.subject_code || "Not set"}
              </span>
              <span className="rounded-md border border-slate-700 bg-slate-800/80 px-2.5 py-1 text-xs font-medium text-slate-300">
                Semester: {subject.semester || "Not set"}
              </span>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
              <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
                Description
              </p>
              <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-slate-200">
                {subject.description || "No description provided."}
              </p>
            </div>

            <dl className="grid grid-cols-1 gap-3 text-xs text-slate-400 sm:grid-cols-2">
              <div className="rounded-lg border border-slate-800/80 bg-slate-950/50 p-3">
                <dt>Created</dt>
                <dd className="mt-1 font-medium text-slate-200">
                  {formatDate(subject.created_at)}
                </dd>
              </div>
              <div className="rounded-lg border border-slate-800/80 bg-slate-950/50 p-3">
                <dt>Last Updated</dt>
                <dd className="mt-1 font-medium text-slate-200">
                  {formatDate(subject.updated_at)}
                </dd>
              </div>
            </dl>

            <div className="flex items-center justify-end gap-3 border-t border-slate-800 pt-4">
              <button
                type="button"
                onClick={() => onDelete(subject)}
                className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2 text-sm font-medium text-rose-300 hover:bg-rose-500/20 cursor-pointer"
              >
                Delete
              </button>
              <button
                type="button"
                onClick={() => onEdit(subject)}
                className="rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-indigo-500 cursor-pointer"
              >
                Edit Subject
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
