export function SubjectCard({ subject, onView, onEdit, onDelete }) {
  return (
    <article className="flex flex-col justify-between rounded-2xl border border-slate-800 bg-slate-900/75 p-5 shadow-lg transition hover:border-slate-700">
      <div>
        <div className="flex flex-wrap items-center gap-2">
          {subject.subject_code && (
            <span className="rounded-md border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-xs font-medium text-indigo-300">
              {subject.subject_code}
            </span>
          )}
          {subject.semester && (
            <span className="rounded-md border border-slate-700 bg-slate-800/80 px-2 py-0.5 text-xs text-slate-300">
              {subject.semester}
            </span>
          )}
        </div>

        <h3 className="mt-3 text-base font-semibold text-white">
          {subject.name}
        </h3>

        <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-slate-400">
          {subject.description || "No description added yet."}
        </p>
      </div>

      <div className="mt-5 flex items-center justify-between gap-2 border-t border-slate-800/80 pt-3.5">
        <button
          type="button"
          onClick={() => onView(subject)}
          className="text-xs font-medium text-indigo-400 hover:text-indigo-300 transition cursor-pointer"
        >
          View Details
        </button>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onEdit(subject)}
            aria-label={`Edit ${subject.name}`}
            className="rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs font-medium text-slate-300 hover:border-slate-600 hover:text-white transition cursor-pointer"
          >
            Edit
          </button>
          <button
            type="button"
            onClick={() => onDelete(subject)}
            aria-label={`Delete ${subject.name}`}
            className="rounded-md border border-rose-500/30 bg-rose-500/10 px-2.5 py-1 text-xs font-medium text-rose-300 hover:bg-rose-500/20 transition cursor-pointer"
          >
            Delete
          </button>
        </div>
      </div>
    </article>
  );
}
