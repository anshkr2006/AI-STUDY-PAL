import { useEffect, useState } from "react";
import { uploadDocument } from "../../api/documents";

const MAX_SIZE_BYTES = 20 * 1024 * 1024;

export function UploadDocumentModal({ isOpen, subjects, onClose, onUploaded }) {
  const [subjectId, setSubjectId] = useState("");
  const [category, setCategory] = useState("notes");
  const [title, setTitle] = useState("");
  const [file, setFile] = useState(null);
  const [progress, setProgress] = useState(0);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!isOpen) return;
    setSubjectId(subjects[0]?.id ? String(subjects[0].id) : "");
    setCategory("notes");
    setTitle("");
    setFile(null);
    setProgress(0);
    setError("");
  }, [isOpen, subjects]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const onKey = (e) => {
      if (e.key === "Escape" && !isUploading) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isOpen, isUploading, onClose]);

  if (!isOpen) return null;

  const handleFileChange = (event) => {
    const selected = event.target.files?.[0] || null;
    setError("");
    if (!selected) {
      setFile(null);
      return;
    }
    if (!selected.name.toLowerCase().endsWith(".pdf")) {
      setError("Only PDF files (.pdf) are allowed.");
      setFile(null);
      return;
    }
    if (selected.size > MAX_SIZE_BYTES) {
      setError("File size must be 20 MB or smaller.");
      setFile(null);
      return;
    }
    setFile(selected);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    if (!subjectId) {
      setError("Please select a subject first.");
      return;
    }
    if (!file) {
      setError("Please select a PDF file to upload.");
      return;
    }

    setIsUploading(true);
    setProgress(0);
    try {
      const res = await uploadDocument({
        file,
        subjectId,
        category,
        title,
        onProgress: setProgress,
      });
      onUploaded(res.document);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        style={{ backgroundColor: "var(--modal-overlay)" }}
        className="fixed inset-0 backdrop-blur-[8px]"
        onClick={() => !isUploading && onClose()}
        aria-hidden="true"
      />

      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="upload-doc-title"
        className="glass-modal relative z-10 w-full max-w-lg rounded-3xl p-6"
      >
        <div className="flex items-center justify-between border-b border-border-token pb-4">
          <h2 id="upload-doc-title" className="text-lg font-semibold text-text-primary">
            Upload Study Material (PDF)
          </h2>
          <button
            type="button"
            onClick={onClose}
            disabled={isUploading}
            aria-label="Close upload modal"
            className="rounded-lg p-1.5 text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary cursor-pointer"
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
            className="mt-4 rounded-lg border border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 px-3.5 py-2.5 text-sm text-rose-800 dark:text-rose-300"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="doc-subject"
                className="block text-sm font-medium text-text-primary mb-1.5"
              >
                Subject *
              </label>
              <select
                id="doc-subject"
                value={subjectId}
                onChange={(e) => setSubjectId(e.target.value)}
                required
                className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)]/90 px-3 py-2.5 text-sm text-text-primary outline-none focus:border-indigo-400"
              >
                {subjects.length === 0 ? (
                  <option value="">No subjects available</option>
                ) : (
                  subjects.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))
                )}
              </select>
            </div>

            <div>
              <label
                htmlFor="doc-category"
                className="block text-sm font-medium text-text-primary mb-1.5"
              >
                Document Type *
              </label>
              <select
                id="doc-category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)]/90 px-3 py-2.5 text-sm text-text-primary outline-none focus:border-indigo-400"
              >
                <option value="syllabus">Syllabus PDF</option>
                <option value="notes">Notes / Study Material</option>
                <option value="pyq">Previous Year Paper (PYQ)</option>
              </select>
            </div>
          </div>

          <div>
            <label
              htmlFor="doc-title"
              className="block text-sm font-medium text-text-primary mb-1.5"
            >
              Document Title (optional)
            </label>
            <input
              id="doc-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Defaults to file name if left blank"
              className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)]/90 px-3.5 py-2.5 text-sm text-text-primary placeholder-slate-500 outline-none focus:border-indigo-400"
            />
          </div>

          <div>
            <label
              htmlFor="doc-file"
              className="block text-sm font-medium text-text-primary mb-1.5"
            >
              PDF File (max 20 MB) *
            </label>
            <input
              id="doc-file"
              type="file"
              accept=".pdf,application/pdf"
              onChange={handleFileChange}
              className="w-full rounded-lg border border-dashed border-border-token bg-[var(--glass-bg-subtle)] px-3.5 py-3 text-sm text-text-muted file:mr-3 file:rounded-md file:border-0 file:bg-indigo-600 file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-text-primary hover:file:bg-indigo-500 cursor-pointer"
            />
          </div>

          {isUploading && (
            <div className="space-y-1.5">
              <div className="flex justify-between text-xs text-text-muted">
                <span>
                  {progress < 100
                    ? "Uploading PDF..."
                    : "Extracting pages with PyMuPDF..."}
                </span>
                <span>{progress}%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--glass-bg-subtle)]">
                <div
                  className="h-full bg-indigo-500 transition-[width] duration-150"
                  style={{ width: `${progress}%` }}
                />
              </div>
            </div>
          )}

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={isUploading}
              className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-4 py-2 text-sm font-medium text-text-muted hover:bg-[var(--glass-bg-subtle)] cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isUploading || subjects.length === 0}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-60 cursor-pointer"
            >
              {isUploading ? "Processing..." : "Upload & Extract"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
