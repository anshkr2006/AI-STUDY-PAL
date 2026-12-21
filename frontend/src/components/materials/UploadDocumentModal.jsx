import { useEffect, useRef, useState } from "react";
import { uploadDocument } from "../../api/documents";
import { TaffyUploadButton } from "../ui/TaffyUploadButton";

const MAX_SIZE_BYTES = 20 * 1024 * 1024;
const ABSORB_MS = 720;
const SUCCESS_HOLD_MS = 900;

export function UploadDocumentModal({ isOpen, subjects, onClose, onUploaded }) {
  const [subjectId, setSubjectId] = useState("");
  const [category, setCategory] = useState("notes");
  const [title, setTitle] = useState("");
  const [file, setFile] = useState(null);
  const [progress, setProgress] = useState(0);
  const [isUploading, setIsUploading] = useState(false);
  const [taffyState, setTaffyState] = useState("idle"); // idle | absorbing | uploading | success | error
  const [error, setError] = useState("");

  const mountedRef = useRef(true);
  const inFlightRef = useRef(false);
  const absorbTimerRef = useRef(0);
  const closeTimerRef = useRef(0);
  const uploadDoneRef = useRef(false);

  const clearTimers = () => {
    if (absorbTimerRef.current) {
      window.clearTimeout(absorbTimerRef.current);
      absorbTimerRef.current = 0;
    }
    if (closeTimerRef.current) {
      window.clearTimeout(closeTimerRef.current);
      closeTimerRef.current = 0;
    }
  };

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      clearTimers();
    };
  }, []);

  const prevOpenRef = useRef(false);
  const subjectsRef = useRef(subjects);
  subjectsRef.current = subjects;

  useEffect(() => {
    const justOpened = isOpen && !prevOpenRef.current;
    prevOpenRef.current = isOpen;

    if (!isOpen) {
      clearTimers();
      inFlightRef.current = false;
      uploadDoneRef.current = false;
      return;
    }
    if (!justOpened) return;

    clearTimers();
    inFlightRef.current = false;
    uploadDoneRef.current = false;
    setSubjectId(subjectsRef.current[0]?.id ? String(subjectsRef.current[0].id) : "");
    setCategory("notes");
    setTitle("");
    setFile(null);
    setProgress(0);
    setIsUploading(false);
    setTaffyState("idle");
    setError("");
  }, [isOpen]);

  // If subjects finish loading after the modal opens, select the first one without resetting upload state
  useEffect(() => {
    if (isOpen && !subjectId && subjects[0]?.id) {
      setSubjectId(String(subjects[0].id));
    }
  }, [isOpen, subjectId, subjects]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const onKey = (e) => {
      if (e.key === "Escape" && !isUploading && taffyState !== "success") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isOpen, isUploading, taffyState, onClose]);

  if (!isOpen) return null;

  const handleFileChange = (event) => {
    const selected = event.target.files?.[0] || null;
    setError("");
    if (taffyState === "error") setTaffyState("idle");
    if (!selected) {
      setFile(null);
      return;
    }
    if (!selected.name.toLowerCase().endsWith(".pdf")) {
      setError("Only PDF files (.pdf) are allowed.");
      setTaffyState("error");
      setFile(null);
      return;
    }
    if (selected.size > MAX_SIZE_BYTES) {
      setError("File size must be 20 MB or smaller.");
      setTaffyState("error");
      setFile(null);
      return;
    }
    setFile(selected);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (inFlightRef.current || taffyState === "success") return;

    setError("");

    if (!subjectId) {
      setError("Please select a subject first.");
      setTaffyState("error");
      return;
    }
    if (!file) {
      setError("Please select a PDF file to upload.");
      setTaffyState("error");
      return;
    }

    clearTimers();
    inFlightRef.current = true;
    uploadDoneRef.current = false;
    setIsUploading(true);
    setProgress(0);
    setTaffyState("absorbing");

    // Advance from absorption into liquid transfer bulge once the membrane closes
    absorbTimerRef.current = window.setTimeout(() => {
      if (!mountedRef.current || uploadDoneRef.current) return;
      setTaffyState("uploading");
    }, ABSORB_MS);

    try {
      const res = await uploadDocument({
        file,
        subjectId,
        category,
        title,
        onProgress: (pct) => {
          if (mountedRef.current) setProgress(pct);
        },
      });
      uploadDoneRef.current = true;
      clearTimers();
      if (!mountedRef.current) return;

      setProgress(100);
      setTaffyState("success");
      onUploaded(res.document);

      // Keep the emerald flood + drawn checkmark visible briefly before closing
      closeTimerRef.current = window.setTimeout(() => {
        if (!mountedRef.current) return;
        inFlightRef.current = false;
        setIsUploading(false);
        onClose();
      }, SUCCESS_HOLD_MS);
    } catch (err) {
      uploadDoneRef.current = true;
      clearTimers();
      inFlightRef.current = false;
      if (!mountedRef.current) return;

      setIsUploading(false);
      setTaffyState("error");
      setError(err instanceof Error ? err.message : "Upload failed.");
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        style={{ backgroundColor: "var(--modal-overlay)" }}
        className="fixed inset-0 backdrop-blur-[8px]"
        onClick={() => !isUploading && taffyState !== "success" && onClose()}
        aria-hidden="true"
      />

      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="upload-doc-title"
        className="glass-modal relative z-10 w-full max-w-lg rounded-3xl p-6 overflow-visible"
      >
        <div className="flex items-center justify-between border-b border-border-token pb-4">
          <h2 id="upload-doc-title" className="text-lg font-semibold text-text-primary">
            Upload Study Material (PDF)
          </h2>
          <button
            type="button"
            onClick={onClose}
            disabled={isUploading || taffyState === "success"}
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
            className="mt-4 rounded-lg border border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-500/15 px-3.5 py-2.5 text-sm text-rose-800 dark:text-rose-300"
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
              className="w-full rounded-lg border border-dashed border-border-token bg-[var(--glass-bg-subtle)] px-3.5 py-3 text-sm text-text-muted file:mr-3 file:rounded-md file:border-0 file:bg-indigo-600 file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-white hover:file:bg-indigo-500 cursor-pointer"
            />
          </div>

          <div className="flex flex-wrap items-center justify-end gap-3 pt-6">
            <button
              type="button"
              onClick={onClose}
              disabled={isUploading || taffyState === "success"}
              className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-4 py-2 text-sm font-medium text-text-muted hover:text-text-primary disabled:opacity-50 cursor-pointer"
            >
              Cancel
            </button>
            <TaffyUploadButton
              type="submit"
              status={taffyState}
              progress={progress}
              disabled={subjects.length === 0}
              idleLabel="Upload & Extract"
              errorLabel="Retry Upload"
              successLabel="Uploaded"
            />
          </div>
        </form>
      </div>
    </div>
  );
}
