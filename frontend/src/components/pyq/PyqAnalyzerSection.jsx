import { Upload } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { NewtonCradleLoader } from "../ui/NewtonCradleLoader";
import { Skeleton } from "../ui";
import { listDocuments, uploadDocument } from "../../api/documents";
import {
  deletePyqAnalysis,
  getPyqAnalysis,
  listPyqAnalyses,
  runPyqAnalysis,
  updatePyqQuestion,
} from "../../api/pyq";
import { createSubject, listSubjects } from "../../api/subjects";
import { useAuth } from "../../context/AuthContext";
import { EmptyStateCard } from "../dashboard/EmptyStateCard";
import { NavIcon } from "../dashboard/NavIcon";

export function PyqAnalyzerSection() {
  const { user, guestStatus, refreshGuestStatus } = useAuth();
  const isGuest = Boolean(user?.is_guest);
  const fileInputRef = useRef(null);

  const [subjects, setSubjects] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [savedAnalyses, setSavedAnalyses] = useState([]);

  const [subjectId, setSubjectId] = useState("");
  const [selectedDocIds, setSelectedDocIds] = useState([]);
  const [activeAnalysis, setActiveAnalysis] = useState(null);

  const [editingQuestion, setEditingQuestion] = useState(null);
  const [editForm, setEditForm] = useState({
    question_text: "",
    exam_year: "",
    marks: "",
    topic_name: "",
    unit_name: "",
  });

  const [isLoading, setIsLoading] = useState(true);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [subjRes, docsRes, pyqRes] = await Promise.all([
        listSubjects(),
        listDocuments({ category: "pyq" }),
        listPyqAnalyses(),
      ]);
      const subjList = subjRes.subjects || [];
      setSubjects(subjList);
      setDocuments(docsRes.documents || []);
      setSavedAnalyses(pyqRes.analyses || []);
      if (subjList.length > 0) {
        setSubjectId(previous => previous || String(subjList[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load PYQ data.");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const isSampleDoc = (doc) => /\(Sample Demo\)\s*$/i.test(String(doc?.title || ""));

  const subjectPyqs = useMemo(
    () => documents.filter((d) => String(d.subject_id) === String(subjectId)),
    [documents, subjectId]
  );

  const personalSubjectPyqs = useMemo(
    () => subjectPyqs.filter((d) => !isSampleDoc(d)),
    [subjectPyqs]
  );

  const sampleSubjectPyqs = useMemo(
    () => subjectPyqs.filter((d) => isSampleDoc(d)),
    [subjectPyqs]
  );

  // Never silently combine personal and sample evidence: default to personal docs if present, else sample docs
  useEffect(() => {
    if (personalSubjectPyqs.length > 0) {
      setSelectedDocIds(personalSubjectPyqs.map((d) => d.id));
    } else {
      setSelectedDocIds(sampleSubjectPyqs.map((d) => d.id));
    }
  }, [personalSubjectPyqs, sampleSubjectPyqs]);

  const pyqUsed = guestStatus?.usage?.pyq_analyses_used ?? 0;
  const pyqMax = guestStatus?.limits?.pyq_analyses_max ?? 3;
  const pyqExhausted = isGuest && pyqUsed >= pyqMax;

  const uploadUsed = guestStatus?.usage?.extra_uploads_used ?? 0;
  const uploadMax = guestStatus?.limits?.extra_uploads_max ?? 3;
  const uploadExhausted = isGuest && uploadUsed >= uploadMax;

  const handleDirectUpload = async (event) => {
    const files = Array.from(event.target.files || []);
    if (fileInputRef.current) fileInputRef.current.value = "";
    if (!files.length) return;

    const maxAllowed = isGuest ? Math.max(0, uploadMax - uploadUsed) : 10;
    if (isGuest && files.length > maxAllowed) {
      setError(
        maxAllowed <= 0
          ? "Guest demo personal PDF upload limit reached (3). Create a free account for unlimited uploads."
          : `You can upload ${maxAllowed} more personal PDF${maxAllowed === 1 ? "" : "s"} in this Guest Demo session (max 5 MB each).`
      );
      return;
    }

    setError("");
    setNotice("");
    setIsUploading(true);
    try {
      let targetSubjectId = subjectId;
      // For guests, isolate personal PYQ uploads in a dedicated personal subject rather than mixing into sample subjects
      if (isGuest) {
        const selectedSubj = subjects.find((s) => String(s.id) === String(subjectId));
        const isSampleSubj = selectedSubj && ["OS-301", "DBMS-302", "CN-303"].includes(selectedSubj.subject_code);
        if (!selectedSubj || isSampleSubj) {
          const existingPersonal = subjects.find(
            (s) => !["OS-301", "DBMS-302", "CN-303"].includes(s.subject_code)
          );
          if (existingPersonal) {
            targetSubjectId = String(existingPersonal.id);
          } else {
            const created = await createSubject({
              name: "Personal PYQ Papers",
              subject_code: "MY-PYQ",
              description: "Isolated personal PYQ uploads during Guest Demo.",
            });
            targetSubjectId = String(created.subject.id);
          }
        }
      }

      for (const file of files) {
        await uploadDocument({
          file,
          subjectId: targetSubjectId,
          category: "pyq",
        });
      }

      const [subjRes, docsRes] = await Promise.all([
        listSubjects(),
        listDocuments({ category: "pyq" }),
      ]);
      setSubjects(subjRes.subjects || []);
      setDocuments(docsRes.documents || []);
      setSubjectId(String(targetSubjectId));
      if (isGuest) {
        await refreshGuestStatus?.();
      }
      setNotice(
        `Uploaded ${files.length} personal PYQ PDF${files.length === 1 ? "" : "s"} (isolated from sample courses). Click "Analyze Selected Papers" to run independent PYQ analysis.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload PYQ PDF.");
    } finally {
      setIsUploading(false);
    }
  };

  const handleAnalyze = async () => {
    if (pyqExhausted) {
      setError("Guest demo PYQ analysis limit reached (3). Create a free account to continue.");
      return;
    }
    if (!subjectId || selectedDocIds.length === 0) {
      setError("Select a subject and at least one PYQ PDF.");
      return;
    }
    setError("");
    setNotice("");
    setIsAnalyzing(true);
    try {
      const res = await runPyqAnalysis({
        subjectId,
        documentIds: selectedDocIds,
      });
      setActiveAnalysis(res.analysis);
      setNotice("PYQ analysis completed and saved.");
      const listRes = await listPyqAnalyses();
      setSavedAnalyses(listRes.analyses || []);
      if (isGuest) {
        await refreshGuestStatus?.();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "PYQ analysis failed.");
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleStartEdit = (q) => {
    setEditingQuestion(q);
    setEditForm({
      question_text: q.question_text || "",
      exam_year: q.exam_year ?? "",
      marks: q.marks ?? "",
      topic_name: q.topic_name || "",
      unit_name: q.unit_name || "",
    });
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    if (!editingQuestion) return;
    setError("");
    try {
      const res = await updatePyqQuestion(editingQuestion.id, {
        question_text: editForm.question_text,
        exam_year: editForm.exam_year === "" ? null : Number(editForm.exam_year),
        marks: editForm.marks === "" ? null : Number(editForm.marks),
        topic_name: editForm.topic_name,
        unit_name: editForm.unit_name,
      });
      setActiveAnalysis(res.analysis);
      setEditingQuestion(null);
      setNotice("Question updated and analytics recalculated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update question.");
    }
  };

  if (isLoading) {
    return (
      <div className="space-y-4" role="status" aria-busy="true" aria-label="Loading PYQ Analyzer">
        <span className="sr-only">Loading PYQ Analyzer...</span>
        <Skeleton className="h-40 w-full rounded-2xl" />
        <div className="grid gap-4 sm:grid-cols-2">
          <Skeleton className="h-56 w-full rounded-2xl" />
          <Skeleton className="h-56 w-full rounded-2xl" />
        </div>
      </div>
    );
  }

  const analytics = activeAnalysis?.analytics;
  const maxFreq = Math.max(
    1,
    ...(analytics?.topic_frequency?.map((t) => t.frequency) || [1])
  );
  const maxUnitMarks = Math.max(
    1,
    ...(analytics?.unit_distribution?.map((u) => u.known_marks || u.question_count) || [1])
  );

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl">
        <h2 className="text-xl font-semibold text-text-primary">
          Previous Year Question Paper Analyzer
        </h2>
        <p className="mt-1 text-sm text-text-muted">
          Extract questions, detect semantic repeats across years, and inspect
          historical topic & unit marks distribution.
        </p>

        {error && (
          <div role="alert" className="mt-4 rounded-lg border border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 px-4 py-3 text-sm text-rose-800 dark:text-rose-300">
            {error}
          </div>
        )}
        {notice && (
          <div role="status" className="mt-4 rounded-lg border border-emerald-300 dark:border-emerald-500/30 bg-emerald-100 dark:bg-emerald-100 dark:bg-emerald-500/15 px-4 py-3 text-sm text-emerald-800 dark:text-emerald-300">
            {notice}
          </div>
        )}

        {subjects.length === 0 ? (
          <div className="mt-5">
            <EmptyStateCard
              title="No subjects available"
              description="Create a subject and upload PYQ PDFs in Study Materials first."
              icon={<NavIcon id="pyq" />}
            />
          </div>
        ) : (
          <div className="mt-5 space-y-4">
            <div className="max-w-sm">
              <label htmlFor="pyq-subject" className="block text-sm font-medium text-text-primary mb-1.5">
                Subject
              </label>
              <select
                id="pyq-subject"
                value={subjectId}
                onChange={(e) => {
                  const nextId = e.target.value;
                  setSubjectId(nextId);
                  setActiveAnalysis((prev) =>
                    prev && String(prev.subject_id) !== String(nextId) ? null : prev
                  );
                }}
                className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)]/90 px-3 py-2.5 text-sm text-text-primary outline-none focus:border-accent"
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                <p className="text-sm font-medium text-text-primary">
                  Select PYQ PDFs
                  {isGuest && (
                    <span className="ml-2 text-xs font-normal text-text-muted">
                      (PYQ Analyses: {pyqUsed}/{pyqMax} · Personal PDFs: {uploadUsed}/{uploadMax})
                    </span>
                  )}
                </p>
                <div className="flex items-center gap-2">
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept="application/pdf,.pdf"
                    multiple
                    onChange={handleDirectUpload}
                    className="hidden"
                    aria-label="Upload personal PYQ PDF files"
                    data-testid="pyq-direct-upload-input"
                  />
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={isUploading || uploadExhausted}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-1.5 text-xs font-semibold text-text-primary hover:border-accent/40 disabled:opacity-50 cursor-pointer"
                  >
                    <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                    {isUploading ? "Uploading..." : uploadExhausted ? "Upload Limit Reached (3/3)" : "Upload PYQ PDF(s)"}
                  </button>
                </div>
              </div>
              <p className="mb-2.5 text-xs text-text-muted">
                No syllabus or lecture notes required—you can upload 1–3 PYQ PDFs directly for independent past-paper analysis.
              </p>
              {subjectPyqs.length === 0 ? (
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-text-muted rounded-xl border border-dashed border-border-strong bg-[var(--glass-bg-subtle)] p-3.5">
                  <span>No PYQ PDFs uploaded for this subject yet. Upload PYQ PDFs above or in Study Materials.</span>
                  <a
                    href="/dashboard/materials"
                    className="font-semibold text-accent-text hover:underline shrink-0"
                  >
                    Go to Study Materials &rarr;
                  </a>
                </div>
              ) : (
                <div className="space-y-2.5">
                  {personalSubjectPyqs.length > 0 && (
                    <div className="space-y-1.5">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-accent-text">
                        Personal Uploads
                      </p>
                      <div className="flex flex-wrap gap-2">
                        {personalSubjectPyqs.map((doc) => {
                          const checked = selectedDocIds.includes(doc.id);
                          return (
                            <label
                              key={doc.id}
                              className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-xs cursor-pointer ${
                                checked
                                  ? "border-accent/35 bg-accent-soft text-accent-text"
                                  : "border-border-token bg-[var(--glass-bg-subtle)] text-text-muted"
                              }`}
                            >
                              <input
                                type="checkbox"
                                checked={checked}
                                onChange={() =>
                                  setSelectedDocIds((prev) =>
                                    prev.filter((id) => personalSubjectPyqs.some((p) => p.id === id))
                                      .includes(doc.id)
                                      ? prev.filter((i) => i !== doc.id)
                                      : [...prev.filter((id) => personalSubjectPyqs.some((p) => p.id === id)), doc.id]
                                  )
                                }
                                className="accent-[#073DF3]"
                              />
                              <span>{doc.title}</span>
                            </label>
                          );
                        })}
                      </div>
                    </div>
                  )}
                  {sampleSubjectPyqs.length > 0 && (
                    <div className="space-y-1.5">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted">
                        Sample Demo Papers
                      </p>
                      <div className="flex flex-wrap gap-2">
                        {sampleSubjectPyqs.map((doc) => {
                          const checked = selectedDocIds.includes(doc.id);
                          return (
                            <label
                              key={doc.id}
                              className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-xs cursor-pointer ${
                                checked
                                  ? "border-accent/35 bg-accent-soft text-accent-text"
                                  : "border-border-token bg-[var(--glass-bg-subtle)] text-text-muted"
                              }`}
                            >
                              <input
                                type="checkbox"
                                checked={checked}
                                onChange={() =>
                                  setSelectedDocIds((prev) =>
                                    prev.filter((id) => sampleSubjectPyqs.some((p) => p.id === id))
                                      .includes(doc.id)
                                      ? prev.filter((i) => i !== doc.id)
                                      : [...prev.filter((id) => sampleSubjectPyqs.some((p) => p.id === id)), doc.id]
                                  )
                                }
                                className="accent-[#073DF3]"
                              />
                              <span>{doc.title}</span>
                            </label>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={handleAnalyze}
              disabled={!subjectId || selectedDocIds.length === 0 || isAnalyzing || pyqExhausted}
              className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover disabled:opacity-50 cursor-pointer"
            >
              {pyqExhausted
                ? "PYQ Analysis Limit Reached (3/3)"
                : isAnalyzing
                  ? "Analyzing PYQs..."
                  : "Analyze Selected Papers"}
            </button>
          </div>
        )}
      </section>

      {isAnalyzing && (
        <section className="rounded-2xl border border-border-token glass-surface p-8 shadow-xl">
          <NewtonCradleLoader
            label="Analyzing previous year papers..."
            description="Extracting questions, detecting repeated concept clusters, and balancing topic marks."
          />
        </section>
      )}

      {activeAnalysis && analytics && (
        <div className="space-y-6">
          {/* Disclaimer & Summary */}
          <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="text-lg font-semibold text-text-primary">
                Historical Exam Analytics ({activeAnalysis.total_questions} Questions)
              </h3>
              <span className="rounded-md border border-accent/35 bg-accent-soft px-2.5 py-1 text-xs font-medium text-accent-text">
                {activeAnalysis.repeated_groups_count} Repeated Question Clusters
              </span>
            </div>

            <p className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3.5 py-2 text-xs text-text-muted">
              {analytics.disclaimer}
            </p>

            {/* Charts */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 space-y-3">
                <h4 className="text-sm font-semibold text-text-primary">
                  Topic Occurrence Frequency
                </h4>
                {analytics.topic_frequency.slice(0, 8).map((t) => (
                  <div key={t.topic_name} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="truncate text-text-muted pr-2">
                        {t.topic_name}
                      </span>
                      <span className="text-accent-text font-medium">
                        {t.frequency}x
                      </span>
                    </div>
                    <div className="h-2 w-full rounded-full bg-[var(--glass-bg-subtle)] overflow-hidden">
                      <div
                        className="h-full bg-accent"
                        style={{ width: `${Math.round((t.frequency / maxFreq) * 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 space-y-3">
                <h4 className="text-sm font-semibold text-text-primary">
                  Unit-wise Marks &amp; Question Distribution
                </h4>
                {analytics.unit_distribution.map((u) => {
                  const val = u.known_marks > 0 ? u.known_marks : u.question_count;
                  return (
                    <div key={u.unit_name} className="space-y-1">
                      <div className="flex justify-between text-xs">
                        <span className="truncate text-text-muted pr-2">
                          {u.unit_name}
                        </span>
                        <span className="text-[#c2410c] dark:text-[#ff895e] font-semibold">
                          {u.known_marks > 0
                            ? `${u.known_marks} marks`
                            : `${u.question_count} Qs (marks unknown)`}
                        </span>
                      </div>
                      <div className="h-2 w-full rounded-full bg-[var(--glass-bg-subtle)] overflow-hidden">
                        <div
                          className="h-full bg-[#FF6838] dark:bg-[#ff895e]"
                          style={{ width: `${Math.round((val / maxUnitMarks) * 100)}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </section>

          {/* Repeated Clusters */}
          {analytics.repeated_clusters?.length > 0 && (
            <section className="rounded-2xl border border-border-token glass-surface p-6 space-y-3">
              <h3 className="text-base font-semibold text-text-primary">
                Frequently Repeated Questions
              </h3>
              {analytics.repeated_clusters.map((cluster) => (
                <div
                  key={cluster.repeat_group_id}
                  className="rounded-xl border border-accent/35 bg-accent/5 p-4 space-y-2"
                >
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-accent-text">
                      Topic: {cluster.topic_name}
                    </span>
                    <span className="rounded bg-accent-soft px-2 py-0.5 text-accent-text">
                      Repeated {cluster.occurrence_count} times
                    </span>
                  </div>
                  <ul className="space-y-1 text-xs text-text-muted">
                    {cluster.questions.map((q) => (
                      <li key={q.id}>
                        &bull; {q.question_text}{" "}
                        <span className="text-text-muted">
                          ({q.document_title}, p. {q.page_number}
                          {q.exam_year ? `, ${q.exam_year}` : ""})
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </section>
          )}

          {/* Extracted Questions with Correction */}
          <section className="rounded-2xl border border-border-token glass-surface p-6 space-y-3">
            <h3 className="text-base font-semibold text-text-primary">
              Extracted Questions &amp; Evidence
            </h3>
            <div className="space-y-2.5">
              {activeAnalysis.questions.map((q) => (
                <div
                  key={q.id}
                  className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between"
                >
                  <div className="space-y-1">
                    <p className="text-sm text-text-primary">{q.question_text}</p>
                    <p className="text-xs text-text-muted">
                      {q.document_title} &middot; Page {q.page_number} &middot;{" "}
                      {q.exam_year ? `Year ${q.exam_year}` : "Year unknown"} &middot;{" "}
                      {q.marks !== null ? `${q.marks} marks` : "Marks unknown"} &middot;{" "}
                      <span className="text-accent-text">
                        {q.unit_name} / {q.topic_name}
                      </span>
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleStartEdit(q)}
                    className="self-start shrink-0 rounded-md border border-border-token glass-surface px-2.5 py-1 text-xs text-text-muted hover:text-text-primary cursor-pointer"
                  >
                    Edit
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {/* Saved Analyses */}
      {savedAnalyses.length > 0 && (
        <section className="rounded-2xl border border-border-token glass-surface p-6">
          <h3 className="text-base font-semibold text-text-primary mb-3">
            Saved PYQ Analyses
          </h3>
          <div className="space-y-2">
            {savedAnalyses.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] px-4 py-3 text-sm"
              >
                <div>
                  <p className="font-medium text-text-primary">
                    {item.subject_name} &mdash; {item.total_questions} questions
                  </p>
                  <p className="text-xs text-text-muted">
                    {item.repeated_groups_count} repeated clusters &middot;{" "}
                    {new Date(item.created_at).toLocaleDateString()}
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={async () => {
                      setError("");
                      setNotice("");
                      const res = await getPyqAnalysis(item.id);
                      const reportSubjectId = res.analysis?.subject_id ?? item.subject_id;
                      if (reportSubjectId != null) {
                        setSubjectId(String(reportSubjectId));
                      }
                      setActiveAnalysis(res.analysis);
                    }}
                    className="rounded-md border border-accent/35 bg-accent-soft px-3 py-1 text-xs text-accent-text cursor-pointer"
                  >
                    Open
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await deletePyqAnalysis(item.id);
                      if (activeAnalysis?.id === item.id) setActiveAnalysis(null);
                      setSavedAnalyses((prev) => prev.filter((a) => a.id !== item.id));
                    }}
                    className="rounded-md border border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 px-3 py-1 text-xs text-rose-800 dark:text-rose-300 cursor-pointer"
                  >
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Edit Question Modal */}
      {editingQuestion && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[var(--glass-bg-subtle)] backdrop-blur-xs"
            onClick={() => setEditingQuestion(null)}
            aria-hidden="true"
          />
          <form
            onSubmit={handleSaveEdit}
            role="dialog"
            aria-modal="true"
            className="relative z-10 w-full max-w-lg rounded-2xl border border-border-token glass-surface p-6 shadow-2xl space-y-4"
          >
            <h3 className="text-lg font-semibold text-text-primary">
              Correct Extracted Question
            </h3>
            <textarea
              rows={3}
              required
              value={editForm.question_text}
              onChange={(e) =>
                setEditForm((p) => ({ ...p, question_text: e.target.value }))
              }
              className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
            />
            <div className="grid grid-cols-2 gap-3">
              <input
                type="number"
                placeholder="Year (e.g. 2024)"
                value={editForm.exam_year}
                onChange={(e) =>
                  setEditForm((p) => ({ ...p, exam_year: e.target.value }))
                }
                className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
              />
              <input
                type="number"
                step="0.5"
                placeholder="Marks (leave blank if unknown)"
                value={editForm.marks}
                onChange={(e) =>
                  setEditForm((p) => ({ ...p, marks: e.target.value }))
                }
                className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
              />
              <input
                type="text"
                placeholder="Unit name"
                value={editForm.unit_name}
                onChange={(e) =>
                  setEditForm((p) => ({ ...p, unit_name: e.target.value }))
                }
                className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
              />
              <input
                type="text"
                placeholder="Topic name"
                value={editForm.topic_name}
                onChange={(e) =>
                  setEditForm((p) => ({ ...p, topic_name: e.target.value }))
                }
                className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setEditingQuestion(null)}
                className="rounded-lg border border-border-token px-4 py-2 text-sm text-text-muted cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover cursor-pointer"
              >
                Save Correction
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
