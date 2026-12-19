import { X } from "lucide-react";
import { useEffect, useState } from "react";
import { FormField } from "../FormField";
import { GlassButton, GlassModal, GlassTextarea } from "../ui";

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

  const isEdit = mode === "edit";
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

    if (!trimmedName || trimmedName.length > 150) return;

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

  return (
    <GlassModal
      open={isOpen}
      onClose={() => !isSaving && onClose()}
      title={isEdit ? "Edit Subject" : "Add Subject"}
      maxWidth="max-w-lg"
    >
      <div className="flex items-start justify-between gap-4 border-b border-border-token pb-4">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-accent">
            Course Catalog
          </p>
          <h2 id="subject-form-title" className="mt-1 font-display text-lg font-bold text-text-primary">
            {isEdit ? "Edit Subject" : "Add Subject"}
          </h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          disabled={isSaving}
          aria-label="Close modal"
          className="rounded-lg p-1.5 text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary cursor-pointer"
        >
          <X className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-400"
        >
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-5 space-y-4" noValidate>
        <FormField
          id="subject-name"
          name="name"
          label="Subject Name"
          value={values.name}
          onChange={(e) => setValues((p) => ({ ...p, name: e.target.value }))}
          onBlur={() => setTouched((p) => ({ ...p, name: true }))}
          placeholder="e.g. Data Structures and Algorithms"
          error={nameError}
          required
        />

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <FormField
            id="subject-code"
            name="subject_code"
            label="Subject Code"
            value={values.subject_code}
            onChange={(e) => setValues((p) => ({ ...p, subject_code: e.target.value }))}
            placeholder="e.g. CS201"
          />
          <FormField
            id="subject-semester"
            name="semester"
            label="Semester"
            value={values.semester}
            onChange={(e) => setValues((p) => ({ ...p, semester: e.target.value }))}
            placeholder="e.g. Fall 2026"
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor="subject-description" className="block text-sm font-medium text-text-primary">
            Description
          </label>
          <GlassTextarea
            id="subject-description"
            name="description"
            rows={3}
            value={values.description}
            onChange={(e) => setValues((p) => ({ ...p, description: e.target.value }))}
            placeholder="Course topics, professor notes, or exam focus..."
          />
        </div>

        <div className="flex items-center justify-end gap-3 pt-2">
          <GlassButton variant="secondary" onClick={onClose} disabled={isSaving}>
            Cancel
          </GlassButton>
          <GlassButton type="submit" variant="primary" disabled={isSaving}>
            {isSaving ? "Saving..." : isEdit ? "Save Changes" : "Create Subject"}
          </GlassButton>
        </div>
      </form>
    </GlassModal>
  );
}
