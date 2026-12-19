import { useEffect, useState } from "react";
import {
  getDocumentDownloadUrl,
  getDocumentPreviewUrl,
} from "../../api/documents";

export function DocumentPreviewModal({
  document: doc,
  isLoading,
  error,
  onClose,
}) {
  const [activePage, setActivePage] = useState(1);

  useEffect(() => {
    if (doc?.pages?.length) {
      setActivePage(doc.pages[0].page_number);
    }
  }, [doc]);

  useEffect(() => {
    if (!doc && !isLoading && !error) return undefined;
    const onKey = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [doc, isLoading, error, onClose]);

  if (!doc && !isLoading && !error) return null;

  const currentPageObj = doc?.pages?.find((p) => p.page_number === activePage);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        style={{ backgroundColor: "var(--modal-overlay)" }}
        className="fixed inset-0 backdrop-blur-[8px]"
        onClick={onClose}
        aria-hidden="true"
      />

      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="doc-preview-title"
        className="glass-modal relative z-10 flex max-h-[88vh] w-full max-w-3xl flex-col rounded-3xl p-6"
      >
        <div className="flex items-start justify-between gap-4 border-b border-slate-800 pb-4">
          <div className="min-w-0">
            <p className="text-xs font-medium uppercase tracking-wider text-indigo-400">
              Document Preview & Extracted Text
            </p>
            <h2
              id="doc-preview-title"
              className="mt-1 truncate text-lg font-semibold text-white"
            >
              {isLoading ? "Loading document..." : doc?.title || "Document"}
            </h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close document preview"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white cursor-pointer"
          >
            <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>

        {isLoading ? (
          <div className="flex items-center gap-3 py-10 text-sm text-slate-300">
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-indigo-400 border-t-transparent" />
            <span>Loading extracted pages...</span>
          </div>
        ) : error ? (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300"
          >
            {error}
          </div>
        ) : (
          <div className="mt-4 flex flex-1 flex-col gap-4 overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="rounded-md border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-1 font-medium text-indigo-300 uppercase">
                  {doc.category}
                </span>
                <span className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-slate-300">
                  {doc.page_count} {doc.page_count === 1 ? "page" : "pages"}
                </span>
                <span
                  className={`rounded-md border px-2.5 py-1 font-medium ${
                    doc.extraction_status === "completed"
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                      : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                  }`}
                >
                  Extraction: {doc.extraction_status}
                </span>
              </div>

              <div className="flex items-center gap-2">
                <a
                  href={getDocumentPreviewUrl(doc.id)}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-indigo-500/50 hover:text-white"
                >
                  Open PDF
                </a>
                <a
                  href={getDocumentDownloadUrl(doc.id)}
                  className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-500"
                >
                  Download PDF
                </a>
              </div>
            </div>

            {doc.extraction_error && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-300">
                {doc.extraction_error}
              </div>
            )}

            {doc.pages && doc.pages.length > 0 ? (
              <>
                <div className="flex flex-wrap gap-1.5">
                  {doc.pages.map((p) => (
                    <button
                      key={p.page_number}
                      type="button"
                      onClick={() => setActivePage(p.page_number)}
                      className={`rounded-md px-2.5 py-1 text-xs font-medium transition cursor-pointer ${
                        activePage === p.page_number
                          ? "bg-indigo-600 text-white"
                          : "border border-slate-700 bg-slate-950 text-slate-300 hover:bg-slate-800"
                      }`}
                    >
                      Page {p.page_number}
                    </button>
                  ))}
                </div>

                <div className="flex-1 overflow-y-auto rounded-xl border border-slate-800 bg-slate-950 p-4">
                  <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-200">
                    {currentPageObj?.text_content ||
                      "No selectable text on this page."}
                  </pre>
                </div>
              </>
            ) : (
              <div className="rounded-xl border border-slate-800 bg-slate-950 p-6 text-center text-xs text-slate-400">
                No extracted page content available.
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
