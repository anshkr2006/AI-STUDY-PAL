import { useCallback, useEffect, useState } from "react";
import { Skeleton } from "../ui";
import {
  deleteDocument,
  getDocument,
  getDocumentDownloadUrl,
  listDocuments,
} from "../../api/documents";
import { listSubjects } from "../../api/subjects";
import { EmptyStateCard } from "../dashboard/EmptyStateCard";
import { NavIcon } from "../dashboard/NavIcon";
import { DocumentPreviewModal } from "./DocumentPreviewModal";
import { UploadDocumentModal } from "./UploadDocumentModal";

const CATEGORY_LABELS = {
  syllabus: "Syllabus",
  notes: "Notes",
  pyq: "PYQ",
};

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function MaterialsSection() {
  const [documents, setDocuments] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [subjects, setSubjects] = useState([]);

  const [search, setSearch] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState(null);

  const [uploadOpen, setUploadOpen] = useState(false);
  const [previewState, setPreviewState] = useState({
    document: null,
    isLoading: false,
    error: "",
  });
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const fetchAll = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [docsRes, subjRes] = await Promise.all([
        listDocuments({
          subjectId: subjectFilter,
          category: categoryFilter,
          search,
        }),
        listSubjects(),
      ]);
      setDocuments(docsRes.documents || []);
      setTotalCount(docsRes.total ?? 0);
      setSubjects(subjRes.subjects || []);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load study materials."
      );
    } finally {
      setIsLoading(false);
    }
  }, [subjectFilter, categoryFilter, search]);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  const handleOpenPreview = async (doc) => {
    setPreviewState({ document: null, isLoading: true, error: "" });
    try {
      const res = await getDocument(doc.id);
      setPreviewState({ document: res.document, isLoading: false, error: "" });
    } catch (err) {
      setPreviewState({
        document: null,
        isLoading: false,
        error:
          err instanceof Error ? err.message : "Failed to load document preview.",
      });
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      await deleteDocument(deleteTarget.id);
      setNotice({
        type: "success",
        message: `"${deleteTarget.title}" deleted.`,
      });
      setDeleteTarget(null);
      await fetchAll();
    } catch (err) {
      setNotice({
        type: "error",
        message:
          err instanceof Error ? err.message : "Failed to delete document.",
      });
    } finally {
      setIsDeleting(false);
    }
  };

  const hasFilters = Boolean(search.trim() || subjectFilter || categoryFilter);

  return (
    <div className="space-y-6">
      {/* Header & Filters */}
      <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="text-xl font-semibold text-text-primary">
                Study Materials
              </h2>
              <span className="rounded-full border border-indigo-300 dark:border-indigo-500/40 bg-indigo-100 dark:bg-indigo-100 dark:bg-indigo-500/15 px-2.5 py-0.5 text-xs font-medium text-indigo-700 dark:text-indigo-300">
                {totalCount} {totalCount === 1 ? "PDF" : "PDFs"}
              </span>
            </div>
            <p className="mt-1 text-sm text-text-muted">
              Upload syllabus PDFs, lecture notes, and past question papers with
              page-preserved text extraction.
            </p>
          </div>

          <button
            type="button"
            onClick={() => setUploadOpen(true)}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-500 transition cursor-pointer"
          >
            <span>+ Upload PDF</span>
          </button>
        </div>

        <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-4">
          <input
            type="search"
            aria-label="Search study materials"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search title or filename..."
            className="sm:col-span-2 rounded-lg border border-border-token bg-[var(--glass-bg-subtle)]/90 px-3.5 py-2 text-sm text-text-primary placeholder-slate-500 outline-none focus:border-indigo-400"
          />

          <select
            aria-label="Filter by subject"
            value={subjectFilter}
            onChange={(e) => setSubjectFilter(e.target.value)}
            className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)]/90 px-3 py-2 text-sm text-text-primary outline-none focus:border-indigo-400"
          >
            <option value="">All Subjects</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>

          <div className="flex gap-2">
            <select
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="flex-1 rounded-lg border border-border-token bg-[var(--glass-bg-subtle)]/90 px-3 py-2 text-sm text-text-primary outline-none focus:border-indigo-400"
            >
              <option value="">All Types</option>
              <option value="syllabus">Syllabus</option>
              <option value="notes">Notes</option>
              <option value="pyq">PYQ</option>
            </select>
            {hasFilters && (
              <button
                type="button"
                onClick={() => {
                  setSearch("");
                  setSubjectFilter("");
                  setCategoryFilter("");
                }}
                className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-xs text-text-muted hover:bg-[var(--glass-bg-subtle)] cursor-pointer"
              >
                Clear
              </button>
            )}
          </div>
        </div>
      </section>

      {notice && (
        <div
          role={notice.type === "error" ? "alert" : "status"}
          className={`flex items-center justify-between rounded-xl border px-4 py-3 text-sm ${
            notice.type === "error"
              ? "border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 text-rose-800 dark:text-rose-300"
              : "border-emerald-300 dark:border-emerald-500/30 bg-emerald-100 dark:bg-emerald-100 dark:bg-emerald-500/15 text-emerald-800 dark:text-emerald-300"
          }`}
        >
          <span>{notice.message}</span>
          <button
            type="button"
            onClick={() => setNotice(null)}
            className="text-xs opacity-80 hover:opacity-100 cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {isLoading ? (
        <div className="space-y-4" role="status" aria-busy="true" aria-label="Loading study materials">
          <span className="sr-only">Loading study materials...</span>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Skeleton className="h-44 w-full rounded-2xl" />
            <Skeleton className="h-44 w-full rounded-2xl" />
            <Skeleton className="h-44 w-full rounded-2xl" />
          </div>
        </div>
      ) : error ? (
        <div
          role="alert"
          className="rounded-2xl border border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 p-6 text-center text-sm text-rose-800 dark:text-rose-300"
        >
          {error}
        </div>
      ) : documents.length === 0 ? (
        <section className="rounded-2xl border border-border-token glass-surface p-6">
          <EmptyStateCard
            title={
              hasFilters
                ? "No documents match your filters"
                : "No study materials uploaded yet"
            }
            description={
              subjects.length === 0
                ? "Create a subject in My Subjects first, then upload your syllabus, notes, or PYQ PDFs."
                : "Upload your syllabus PDF, lecture notes, or past question papers to extract searchable page text."
            }
            icon={<NavIcon id="materials" />}
          />
        </section>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {documents.map((doc) => (
            <article
              key={doc.id}
              className="flex flex-col justify-between rounded-2xl border border-border-token glass-surface p-5 shadow-lg"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md border border-indigo-300 dark:border-indigo-500/40 bg-indigo-100 dark:bg-indigo-100 dark:bg-indigo-500/15 px-2 py-0.5 text-xs font-medium text-indigo-700 dark:text-indigo-300">
                    {CATEGORY_LABELS[doc.category] || doc.category}
                  </span>
                  <span
                    className={`rounded-md border px-2 py-0.5 text-xs ${
                      doc.extraction_status === "completed"
                        ? "border-emerald-300 dark:border-emerald-500/30 bg-emerald-100 dark:bg-emerald-100 dark:bg-emerald-500/15 text-emerald-800 dark:text-emerald-300"
                        : "border-amber-300 dark:border-amber-500/35 bg-amber-100 dark:bg-amber-100 dark:bg-amber-500/15 text-amber-800 dark:text-amber-300"
                    }`}
                  >
                    {doc.extraction_status}
                  </span>
                </div>

                <h3
                  title={doc.title}
                  className="mt-3 truncate text-base font-semibold text-text-primary"
                >
                  {doc.title}
                </h3>
                {doc.original_filename && (
                  <p
                    title={doc.original_filename}
                    className="mt-0.5 truncate text-xs text-text-muted"
                  >
                    {doc.original_filename}
                  </p>
                )}
                <p
                  title={`${doc.subject_name || "Subject"} · ${doc.page_count} ${doc.page_count === 1 ? "page" : "pages"} · ${formatBytes(doc.file_size)}`}
                  className="mt-1 truncate text-xs text-text-muted"
                >
                  {doc.subject_name || "Subject"} &middot; {doc.page_count}{" "}
                  {doc.page_count === 1 ? "page" : "pages"} &middot;{" "}
                  {formatBytes(doc.file_size)}
                </p>
                {doc.extraction_error && (
                  <p className="mt-2 line-clamp-2 text-xs text-amber-800 dark:text-amber-300">
                    {doc.extraction_error}
                  </p>
                )}
              </div>

              <div className="mt-5 flex items-center justify-between gap-2 border-t border-border-token pt-3.5">
                <button
                  type="button"
                  onClick={() => handleOpenPreview(doc)}
                  className="text-xs font-medium text-indigo-700 dark:text-indigo-300 hover:text-indigo-600 dark:hover:text-indigo-200 cursor-pointer"
                >
                  Preview Text
                </button>
                <div className="flex items-center gap-2">
                  <a
                    href={getDocumentDownloadUrl(doc.id)}
                    className="rounded-md border border-border-token bg-[var(--glass-bg-subtle)] px-2.5 py-1 text-xs font-medium text-text-muted hover:text-text-primary"
                  >
                    Download
                  </a>
                  <button
                    type="button"
                    onClick={() => setDeleteTarget(doc)}
                    className="rounded-md border border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 px-2.5 py-1 text-xs font-medium text-rose-800 dark:text-rose-300 hover:bg-rose-500/20 cursor-pointer"
                  >
                    Delete
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      <UploadDocumentModal
        isOpen={uploadOpen}
        subjects={subjects}
        onClose={() => setUploadOpen(false)}
        onUploaded={(doc) => {
          setNotice({
            type: "success",
            message: `"${doc.title}" uploaded (${doc.page_count} pages extracted).`,
          });
          fetchAll();
        }}
      />

      <DocumentPreviewModal
        document={previewState.document}
        isLoading={previewState.isLoading}
        error={previewState.error}
        onClose={() =>
          setPreviewState({ document: null, isLoading: false, error: "" })
        }
      />

      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[var(--glass-bg-subtle)] backdrop-blur-xs"
            onClick={() => !isDeleting && setDeleteTarget(null)}
            aria-hidden="true"
          />
          <div
            role="dialog"
            aria-modal="true"
            className="relative z-10 w-full max-w-md rounded-2xl border border-border-token glass-surface p-6 shadow-2xl"
          >
            <h2 className="text-lg font-semibold text-text-primary">Delete Document</h2>
            <p className="mt-2 text-sm text-text-muted">
              Delete <span className="font-medium text-text-primary">{deleteTarget.title}</span>? The stored PDF and extracted pages will be permanently removed.
            </p>
            <div className="mt-6 flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                disabled={isDeleting}
                className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-4 py-2 text-sm text-text-muted cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleDelete}
                disabled={isDeleting}
                className="rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-500 disabled:opacity-60 cursor-pointer"
              >
                {isDeleting ? "Deleting..." : "Delete"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
