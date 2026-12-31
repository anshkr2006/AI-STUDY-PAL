import { X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { FormField } from "../FormField";
import { GlassButton, GlassModal, GlassTextarea } from "../ui";

export function SubjectFormModal({
  isOpen,
  mode,
  initialSubject,
  onClose,
  onSubmit,
}) {
  const nameInputRef = useRef(null);
  const [values, setValues] = useState({
    name: "",
    subject_code: "",
    semester: "",
    description: "",
  });
  const [touched, setTouched] = useState({ name: false, subject_code: false, semester: false });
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
    setTouched({ name: false, subject_code: false, semester: false });
    setSubmitted(false);
    setError("");
  }, [isOpen, initialSubject]);

  const isEdit = mode === "edit";
  const trimmedName = values.name.trim();
  const trimmedCode = values.subject_code.trim();
  const trimmedSemester = values.semester.trim();
  const trimmedDescription = values.description.trim();

  const nameError =
    touched.name || submitted
      ? !trimmedName
        ? "Subject name is required."
        : trimmedName.length > 150
        ? "Subject name must be 150 characters or fewer."
        : undefined
      : undefined;

  const codeError =
    (touched.subject_code || submitted) && trimmedCode.length > 40
      ? "Subject code must be 40 characters or fewer."
      : undefined;

  const semesterError =
    (touched.semester || submitted) && trimmedSemester.length > 50
      ? "Semester must be 50 characters or fewer."
      : undefined;

  const descError =
    submitted && trimmedDescription.length > 2000
      ? "Description must be 2000 characters or fewer."
      : undefined;

  const handleClose = useCallback(() => {
    if (!isSaving) onClose?.();
  }, [isSaving, onClose]);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (isSaving) return;
    setSubmitted(true);
    setError("");

    if (
      !trimmedName ||
      trimmedName.length > 150 ||
      trimmedCode.length > 40 ||
      trimmedSemester.length > 50 ||
      trimmedDescription.length > 2000
    ) {
      return;
    }

    setIsSaving(true);
    try {
      await onSubmit({
        name: trimmedName,
        subject_code: trimmedCode,
        semester: trimmedSemester,
        description: trimmedDescription,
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
      onClose={handleClose}
      title={isEdit ? "Edit Subject" : "Add Subject"}
      maxWidth="max-w-lg"
      initialFocusRef={nameInputRef}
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
          onClick={handleClose}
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
          inputRef={nameInputRef}
          id="subject-name"
          name="name"
          label="Subject Name *"
          value={values.name}
          onChange={(e) => setValues((p) => ({ ...p, name: e.target.value }))}
          onBlur={() => setTouched((p) => ({ ...p, name: true }))}
          placeholder="e.g. Computer Networks"
          enterKeyHint="next"
          error={nameError}
          required
        />

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <FormField
            id="subject-code"
            name="subject_code"
            label="Subject Code (optional)"
            value={values.subject_code}
            onChange={(e) => setValues((p) => ({ ...p, subject_code: e.target.value }))}
            onBlur={() => setTouched((p) => ({ ...p, subject_code: true }))}
            placeholder="e.g. CS301"
            enterKeyHint="next"
            error={codeError}
          />
          <FormField
            id="subject-semester"
            name="semester"
            label="Semester (optional)"
            value={values.semester}
            onChange={(e) => setValues((p) => ({ ...p, semester: e.target.value }))}
            onBlur={() => setTouched((p) => ({ ...p, semester: true }))}
            placeholder="e.g. 5 or Fall 2026"
            enterKeyHint="next"
            error={semesterError}
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor="subject-description" className="block text-sm font-medium text-text-primary">
            Description (optional)
          </label>
          <GlassTextarea
            id="subject-description"
            name="description"
            rows={3}
            value={values.description}
            onChange={(e) => setValues((p) => ({ ...p, description: e.target.value }))}
            placeholder="Topics, syllabus notes, or exam focus..."
          />
          {descError && (
            <p className="text-xs text-rose-400" role="status">
              {descError}
            </p>
          )}
        </div>

        <div className="flex items-center justify-end gap-3 pt-2">
          <GlassButton variant="secondary" onClick={handleClose} disabled={isSaving}>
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
