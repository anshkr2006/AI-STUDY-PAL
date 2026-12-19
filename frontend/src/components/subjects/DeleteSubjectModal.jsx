import { useEffect, useState } from "react";
import { GlassButton, GlassModal } from "../ui";

export function DeleteSubjectModal({ subject, onClose, onConfirm }) {
  const [isDeleting, setIsDeleting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (subject) setError("");
  }, [subject]);

  const handleConfirm = async () => {
    if (!subject) return;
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
    <GlassModal
      open={Boolean(subject)}
      onClose={() => !isDeleting && onClose()}
      title="Delete Subject"
      maxWidth="max-w-md"
    >
      <h2 id="delete-subject-title" className="font-display text-lg font-bold text-text-primary">
        Delete Subject
      </h2>
      <p className="mt-2 text-sm text-text-muted">
        Are you sure you want to delete{" "}
        <span className="font-semibold text-text-primary">{subject?.name}</span>?
        This action cannot be undone.
      </p>

      {error && (
        <div
          role="alert"
          className="mt-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-400"
        >
          {error}
        </div>
      )}

      <div className="mt-6 flex items-center justify-end gap-3">
        <GlassButton variant="secondary" onClick={onClose} disabled={isDeleting}>
          Cancel
        </GlassButton>
        <GlassButton variant="danger" onClick={handleConfirm} disabled={isDeleting}>
          {isDeleting ? "Deleting..." : "Delete Subject"}
        </GlassButton>
      </div>
    </GlassModal>
  );
}
