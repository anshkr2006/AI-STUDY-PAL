import { useEffect, useState } from "react";
import { FormField } from "../FormField";

export function SubjectFormModal({
  isOpen,
  mode,
  initialSubject,
  onClose,
  onSubmit,
}) {
  const [values, setValues] = useState({
    name: "",
    subject_code: "",
    semester: "",
    description: "",
  });
  const [touched, setTouched] = useState({ name: false });
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    setValues({
      name: initialSubject?.name || "",
      subject_code: initialSubject?.subject_code || "",
      semester: initialSubject?.semester || "",
      description: initialSubject?.description || "",
    });
    setTouched({ name: false });
    setSubmitted(false);
    setError("");
  }, [isOpen, initialSubject]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === "Escape" && !isSaving) onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, isSaving, onClose]);

  if (!isOpen) return null;

  const trimmedName = values.name.trim();
  const nameError =
    touched.name || submitted
      ? !trimmedName
        ? "Subject name is required."
        : trimmedName.length > 150
        ? "Subject name must be 150 characters or fewer."
        : undefined
      : undefined;

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitted(true);
    setError("");

    if (!trimmedName || trimmedName.length > 150) {
      return;
    }

    setIsSaving(true);
    try {
      await onSubmit({
        name: trimmedName,
        subject_code: values.subject_code.trim(),
        semester: values.semester.trim(),
        description: values.description.trim(),
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save subject.");
    } finally {
      setIsSaving(false);
    }
  };

  const isEdit = mode === "edit";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="fixed inset-0 bg-slate-950/80 backdrop-blur-xs"
        onClick={() => !isSaving && onClose()}
        aria-hidden="true"
      />

      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="subject-modal-title"
        className="relative z-10 w-full max-w-lg rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl"
      >
        <div className="flex items-center justify-between gap-4 border-b border-slate-800 pb-4">
          <h2 id="subject-modal-title" className="text-lg font-semibold text-white">
            {isEdit ? "Edit Subject" : "Add Subject"}
          </h2>
          <button
            type="button"
            onClick={onClose}
            disabled={isSaving}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-100 cursor-pointer"
          >
            <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-300"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate className="mt-5 space-y-4">
          <FormField
            id="subject-name"
            name="name"
            label="Subject Name *"
            value={values.name}
            onChange={(e) => setValues((p) => ({ ...p, name: e.target.value }))}
            onBlur={() => setTouched((p) => ({ ...p, name: true }))}
            placeholder="e.g. Data Structures & Algorithms"
            required
            error={nameError}
          />

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <FormField
              id="subject-code"
              name="subject_code"
              label="Subject Code"
              value={values.subject_code}
              onChange={(e) =>
                setValues((p) => ({ ...p, subject_code: e.target.value }))
              }
              placeholder="e.g. CS201"
            />
            <FormField
              id="subject-semester"
              name="semester"
              label="Semester"
              value={values.semester}
              onChange={(e) =>
                setValues((p) => ({ ...p, semester: e.target.value }))
              }
              placeholder="e.g. Fall 2026"
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="subject-description"
              className="block text-sm font-medium text-slate-200"
            >
              Description
            </label>
            <textarea
              id="subject-description"
              name="description"
              rows={3}
              value={values.description}
              onChange={(e) =>
                setValues((p) => ({ ...p, description: e.target.value }))
              }
              placeholder="Course topics, professor notes, or exam focus..."
              className="w-full rounded-lg border border-slate-700 bg-slate-950/90 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 outline-none transition focus:border-indigo-400 focus:ring-2 focus:ring-indigo-500/25"
            />
          </div>

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={isSaving}
              className="rounded-lg border border-slate-700 bg-slate-950 px-4 py-2 text-sm font-medium text-slate-300 hover:bg-slate-800 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSaving}
              className="flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-60 cursor-pointer"
            >
              {isSaving && (
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
              )}
              <span>
                {isSaving
                  ? "Saving..."
                  : isEdit
                  ? "Save Changes"
                  : "Create Subject"}
              </span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
