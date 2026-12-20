import { useCallback, useEffect, useState } from "react";
import { Skeleton } from "../ui";
import {
  createSubject,
  deleteSubject,
  getSubject,
  listSubjects,
  updateSubject,
} from "../../api/subjects";
import { EmptyStateCard } from "../dashboard/EmptyStateCard";
import { NavIcon } from "../dashboard/NavIcon";
import { DeleteSubjectModal } from "./DeleteSubjectModal";
import { SubjectCard } from "./SubjectCard";
import { SubjectDetailsModal } from "./SubjectDetailsModal";
import { SubjectFormModal } from "./SubjectFormModal";

export function SubjectsSection({
  selectedSubjectId,
  onClearSelectedSubject,
  onSubjectsChanged,
}) {
  const [subjects, setSubjects] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [semesters, setSemesters] = useState([]);
  const [search, setSearch] = useState("");
  const [semesterFilter, setSemesterFilter] = useState("");

  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [notice, setNotice] = useState(null);

  const [formState, setFormState] = useState({
    isOpen: false,
    mode: "create",
    subject: null,
  });
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [detailsState, setDetailsState] = useState({
    subject: null,
    isLoading: false,
    error: "",
  });

  const fetchSubjects = useCallback(async () => {
    setIsLoading(true);
    setLoadError("");
    try {
      const data = await listSubjects({
        search,
        semester: semesterFilter,
      });
      setSubjects(data.subjects || []);
      setTotalCount(data.total ?? 0);
      setSemesters(data.semesters || []);
    } catch (err) {
      setLoadError(
        err instanceof Error ? err.message : "Failed to load subjects."
      );
    } finally {
      setIsLoading(false);
    }
  }, [search, semesterFilter]);

  useEffect(() => {
    fetchSubjects();
  }, [fetchSubjects]);

  useEffect(() => {
    if (!selectedSubjectId) return;
    let cancelled = false;

    const loadDetails = async () => {
      setDetailsState({ subject: null, isLoading: true, error: "" });
      try {
        const data = await getSubject(selectedSubjectId);
        if (!cancelled) {
          setDetailsState({
            subject: data.subject,
            isLoading: false,
            error: "",
          });
        }
      } catch (err) {
        if (!cancelled) {
          setDetailsState({
            subject: null,
            isLoading: false,
            error:
              err instanceof Error
                ? err.message
                : "Unable to load subject details.",
          });
        }
      }
    };

    loadDetails();
    return () => {
      cancelled = true;
    };
  }, [selectedSubjectId]);

  const showNotice = (type, message) => {
    setNotice({ type, message });
  };

  const handleCreateOrEdit = async (payload) => {
    if (formState.mode === "edit" && formState.subject) {
      const res = await updateSubject(formState.subject.id, payload);
      showNotice("success", `"${res.subject.name}" updated successfully.`);
    } else {
      const res = await createSubject(payload);
      showNotice("success", `"${res.subject.name}" added to My Subjects.`);
    }
    await fetchSubjects();
    onSubjectsChanged?.();
  };

  const handleDelete = async (subjectId) => {
    const deletedName = deleteTarget?.name || "Subject";
    await deleteSubject(subjectId);
    if (detailsState.subject?.id === subjectId) {
      setDetailsState({ subject: null, isLoading: false, error: "" });
      onClearSelectedSubject?.();
    }
    showNotice("success", `"${deletedName}" deleted.`);
    await fetchSubjects();
    onSubjectsChanged?.();
  };

  const handleOpenDetails = async (subject) => {
    setDetailsState({ subject, isLoading: false, error: "" });
    try {
      const fresh = await getSubject(subject.id);
      setDetailsState({ subject: fresh.subject, isLoading: false, error: "" });
    } catch {
      // Keep already-loaded subject if refresh fails
    }
  };

  const handleCloseDetails = () => {
    setDetailsState({ subject: null, isLoading: false, error: "" });
    onClearSelectedSubject?.();
  };

  const hasFilters = Boolean(search.trim() || semesterFilter.trim());

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="text-xl font-semibold text-text-primary">My Subjects</h2>
              <span className="rounded-full border border-indigo-300 dark:border-indigo-500/40 bg-indigo-100 dark:bg-indigo-100 dark:bg-indigo-500/15 px-2.5 py-0.5 text-xs font-medium text-indigo-700 dark:text-indigo-300">
                {totalCount} {totalCount === 1 ? "Subject" : "Subjects"}
              </span>
            </div>
            <p className="mt-1 text-sm text-text-muted">
              Manage your enrolled courses, course codes, and semester details.
            </p>
          </div>

          <button
            type="button"
            onClick={() =>
              setFormState({ isOpen: true, mode: "create", subject: null })
            }
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-500 transition cursor-pointer"
          >
            <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <line x1="12" y1="5" x2="12" y2="19" />
              <line x1="5" y1="12" x2="19" y2="12" />
            </svg>
            <span>Add Subject</span>
          </button>
        </div>

        {/* Search & Semester Filter */}
        <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <label htmlFor="subject-search" className="sr-only">
              Search subjects
            </label>
            <input
              id="subject-search"
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by subject name or code..."
              className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)]/90 py-2 pl-9 pr-3.5 text-sm text-text-primary placeholder-slate-500 outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-500/25"
            />
            <svg
              className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-text-muted"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <circle cx="11" cy="11" r="8" />
              <line x1="21" y1="21" x2="16.65" y2="16.65" />
            </svg>
          </div>

          <div className="flex items-center gap-2">
            <label htmlFor="semester-filter" className="sr-only">
              Filter by semester
            </label>
            <select
              id="semester-filter"
              value={semesterFilter}
              onChange={(e) => setSemesterFilter(e.target.value)}
              className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)]/90 px-3 py-2 text-sm text-text-primary outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-500/25"
            >
              <option value="">All Semesters</option>
              {semesters.map((sem) => (
                <option key={sem} value={sem}>
                  {sem}
                </option>
              ))}
            </select>

            {hasFilters && (
              <button
                type="button"
                onClick={() => {
                  setSearch("");
                  setSemesterFilter("");
                }}
                className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-xs font-medium text-text-muted hover:bg-[var(--glass-bg-subtle)] cursor-pointer"
              >
                Clear
              </button>
            )}
          </div>
        </div>
      </section>

      {/* Notifications */}
      {notice && (
        <div
          role={notice.type === "error" ? "alert" : "status"}
          className={`flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-sm ${
            notice.type === "error"
              ? "border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 text-rose-800 dark:text-rose-300"
              : "border-emerald-300 dark:border-emerald-500/30 bg-emerald-100 dark:bg-emerald-100 dark:bg-emerald-500/15 text-emerald-800 dark:text-emerald-300"
          }`}
        >
          <span>{notice.message}</span>
          <button
            type="button"
            onClick={() => setNotice(null)}
            aria-label="Dismiss notification"
            className="text-xs opacity-80 hover:opacity-100 cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Content States */}
      {isLoading ? (
        <div className="space-y-4" role="status" aria-busy="true" aria-label="Loading your subjects">
          <span className="sr-only">Loading your subjects...</span>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Skeleton className="h-40 w-full rounded-2xl" />
            <Skeleton className="h-40 w-full rounded-2xl" />
            <Skeleton className="h-40 w-full rounded-2xl" />
          </div>
        </div>
      ) : loadError ? (
        <div
          role="alert"
          className="rounded-2xl border border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 p-6 text-center"
        >
          <p className="text-sm font-medium text-rose-800 dark:text-rose-300">{loadError}</p>
          <button
            type="button"
            onClick={fetchSubjects}
            className="mt-3 rounded-lg border border-rose-400/40 bg-rose-100 dark:bg-rose-500/15 px-3.5 py-1.5 text-xs font-medium text-rose-800 dark:text-rose-200 hover:bg-rose-500/25 cursor-pointer"
          >
            Retry
          </button>
        </div>
      ) : subjects.length === 0 ? (
        <section className="glass-surface rounded-2xl p-6">
          <EmptyStateCard
            title={
              hasFilters
                ? "No subjects match your filters"
                : "No subjects added yet"
            }
            description={
              hasFilters
                ? "Try adjusting your search query or selecting a different semester."
                : "Add your first university course to start organizing your academic workspace."
            }
            icon={<NavIcon id="subjects" />}
            actionLabel={hasFilters ? undefined : "Add your first subject"}
            onAction={
              hasFilters
                ? undefined
                : () => setFormState({ isOpen: true, mode: "create", subject: null })
            }
          />
        </section>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {subjects.map((subject) => (
            <SubjectCard
              key={subject.id}
              subject={subject}
              onView={handleOpenDetails}
              onEdit={(s) =>
                setFormState({ isOpen: true, mode: "edit", subject: s })
              }
              onDelete={(s) => setDeleteTarget(s)}
            />
          ))}
        </div>
      )}

      {/* Modals */}
      <SubjectFormModal
        isOpen={formState.isOpen}
        mode={formState.mode}
        initialSubject={formState.subject}
        onClose={() =>
          setFormState({ isOpen: false, mode: "create", subject: null })
        }
        onSubmit={handleCreateOrEdit}
      />

      <DeleteSubjectModal
        subject={deleteTarget}
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleDelete}
      />

      <SubjectDetailsModal
        subject={detailsState.subject}
        isLoading={detailsState.isLoading}
        error={detailsState.error}
        onClose={handleCloseDetails}
        onEdit={(s) => {
          handleCloseDetails();
          setFormState({ isOpen: true, mode: "edit", subject: s });
        }}
        onDelete={(s) => {
          handleCloseDetails();
          setDeleteTarget(s);
        }}
      />
    </div>
  );
}
