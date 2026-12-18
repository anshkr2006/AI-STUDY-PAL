import { useEffect, useState } from "react";

export function DeleteSubjectModal({ subject, onClose, onConfirm }) {
  const [isDeleting, setIsDeleting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!subject) return undefined;
    setError("");
    const handleKeyDown = (event) => {
      if (event.key === "Escape" && !isDeleting) onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [subject, isDeleting, onClose]);

  if (!subject) return null;

  const handleConfirm = async () => {
    setIsDeleting(true);
    setError("");
    try {
      await onConfirm(subject.id);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete subject.");
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="fixed inset-0 bg-slate-950/80 backdrop-blur-xs"
        onClick={() => !isDeleting && onClose()}
        aria-hidden="true"
      />

      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-subject-title"
        className="relative z-10 w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl"
      >
        <h2 id="delete-subject-title" className="text-lg font-semibold text-white">
          Delete Subject
        </h2>
        <p className="mt-2 text-sm text-slate-400">
          Are you sure you want to delete{" "}
          <span className="font-medium text-slate-200">{subject.name}</span>?
          This action cannot be undone.
        </p>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-300"
          >
            {error}
          </div>
        )}

        <div className="mt-6 flex items-center justify-end gap-3">
          <button
            type="button"
            onClick={onClose}
            disabled={isDeleting}
            className="rounded-lg border border-slate-700 bg-slate-950 px-4 py-2 text-sm font-medium text-slate-300 hover:bg-slate-800 cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleConfirm}
            disabled={isDeleting}
            className="flex items-center gap-2 rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-500 disabled:opacity-60 cursor-pointer"
          >
            {isDeleting && (
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
            )}
            <span>{isDeleting ? "Deleting..." : "Delete Subject"}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
