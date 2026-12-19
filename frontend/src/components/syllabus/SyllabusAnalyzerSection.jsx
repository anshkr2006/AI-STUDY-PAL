import { useCallback, useEffect, useMemo, useState } from "react";
import { Skeleton } from "../ui";
import { listDocuments } from "../../api/documents";
import { listSubjects } from "../../api/subjects";
import {
  deleteSyllabusAnalysis,
  extractSyllabusTopics,
  getSyllabusAnalysis,
  listSyllabusAnalyses,
  runSyllabusAnalysis,
} from "../../api/syllabus";
import { EmptyStateCard } from "../dashboard/EmptyStateCard";
import { NavIcon } from "../dashboard/NavIcon";

const STATUS_BADGES = {
  covered: "border-emerald-300 dark:border-emerald-500/30 bg-emerald-100 dark:bg-emerald-100 dark:bg-emerald-500/15 text-emerald-800 dark:text-emerald-300",
  partial: "border-amber-300 dark:border-amber-500/35 bg-amber-100 dark:bg-amber-100 dark:bg-amber-500/15 text-amber-800 dark:text-amber-300",
  missing: "border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 text-rose-800 dark:text-rose-300",
};

export function SyllabusAnalyzerSection() {
  const [subjects, setSubjects] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [savedAnalyses, setSavedAnalyses] = useState([]);

  const [subjectId, setSubjectId] = useState("");
  const [syllabusDocId, setSyllabusDocId] = useState("");
  const [selectedNoteIds, setSelectedNoteIds] = useState([]);

  const [editableUnits, setEditableUnits] = useState([]);
  const [activeAnalysis, setActiveAnalysis] = useState(null);
  const [topicFilter, setTopicFilter] = useState("all");

  const [isLoading, setIsLoading] = useState(true);
  const [isExtracting, setIsExtracting] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadInitialData = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [subjRes, docsRes, analysesRes] = await Promise.all([
        listSubjects(),
        listDocuments(),
        listSyllabusAnalyses(),
      ]);
      const subjList = subjRes.subjects || [];
      setSubjects(subjList);
      setDocuments(docsRes.documents || []);
      setSavedAnalyses(analysesRes.analyses || []);
      if (subjList.length > 0 && !subjectId) {
        setSubjectId(String(subjList[0].id));
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load analyzer data."
      );
    } finally {
      setIsLoading(false);
    }
  }, [subjectId]);

  useEffect(() => {
    loadInitialData();
  }, [loadInitialData]);

  const subjectDocs = useMemo(
    () => documents.filter((d) => String(d.subject_id) === String(subjectId)),
    [documents, subjectId]
  );

  const syllabusDocs = useMemo(
    () => subjectDocs.filter((d) => d.category === "syllabus"),
    [subjectDocs]
  );

  const noteDocs = useMemo(
    () => subjectDocs.filter((d) => d.category === "notes"),
    [subjectDocs]
  );

  useEffect(() => {
    setSyllabusDocId(syllabusDocs[0]?.id ? String(syllabusDocs[0].id) : "");
    setSelectedNoteIds(noteDocs.map((d) => d.id));
    setEditableUnits([]);
  }, [subjectId, syllabusDocs.length, noteDocs.length]);

  const handleExtractTopics = async () => {
    if (!syllabusDocId) {
      setError("Please select a syllabus PDF first.");
      return;
    }
    setError("");
    setNotice("");
    setIsExtracting(true);
    try {
      const res = await extractSyllabusTopics(syllabusDocId);
      setEditableUnits(res.units || []);
      setNotice("Syllabus units and topics extracted. Review or edit them below before running analysis.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Topic extraction failed.");
    } finally {
      setIsExtracting(false);
    }
  };

  const handleRunAnalysis = async () => {
    if (!subjectId || !syllabusDocId || selectedNoteIds.length === 0) {
      setError("Select a subject, syllabus PDF, and at least one notes PDF.");
      return;
    }
    setError("");
    setNotice("");
    setIsAnalyzing(true);
    try {
      const res = await runSyllabusAnalysis({
        subjectId,
        syllabusDocumentId: syllabusDocId,
        noteDocumentIds: selectedNoteIds,
        units: editableUnits.length > 0 ? editableUnits : undefined,
      });
      setActiveAnalysis(res.analysis);
      setNotice("Gap analysis completed and saved to PostgreSQL.");
      const listRes = await listSyllabusAnalyses();
      setSavedAnalyses(listRes.analyses || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gap analysis failed.");
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleToggleNote = (id) => {
    setSelectedNoteIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleUpdateTopicText = (unitIdx, topicIdx, value) => {
    setEditableUnits((prev) =>
      prev.map((u, ui) =>
        ui === unitIdx
          ? {
              ...u,
              topics: u.topics.map((t, ti) => (ti === topicIdx ? value : t)),
            }
          : u
      )
    );
  };

  const handleAddTopic = (unitIdx) => {
    setEditableUnits((prev) =>
      prev.map((u, ui) =>
        ui === unitIdx ? { ...u, topics: [...u.topics, "New Topic"] } : u
      )
    );
  };

  const handleRemoveTopic = (unitIdx, topicIdx) => {
    setEditableUnits((prev) =>
      prev.map((u, ui) =>
        ui === unitIdx
          ? { ...u, topics: u.topics.filter((_, ti) => ti !== topicIdx) }
          : u
      )
    );
  };

  const filteredTopics = useMemo(() => {
    if (!activeAnalysis?.topics) return [];
    if (topicFilter === "all") return activeAnalysis.topics;
    return activeAnalysis.topics.filter((t) => t.status === topicFilter);
  }, [activeAnalysis, topicFilter]);

  if (isLoading) {
    return (
      <div className="space-y-4" role="status" aria-busy="true" aria-label="Loading Syllabus Analyzer">
        <span className="sr-only">Loading Syllabus Analyzer...</span>
        <Skeleton className="h-40 w-full rounded-2xl" />
        <Skeleton className="h-64 w-full rounded-2xl" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Configuration Card */}
      <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl">
        <h2 className="text-xl font-semibold text-text-primary">
          Syllabus vs Notes Gap Analyzer
        </h2>
        <p className="mt-1 text-sm text-text-muted">
          Extract syllabus units, refine topics, and compare against your
          uploaded notes with page-level evidence.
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
              title="No subjects found"
              description="Create a subject in My Subjects and upload a syllabus PDF and notes PDF in Study Materials first."
              icon={<NavIcon id="syllabus" />}
            />
          </div>
        ) : (
          <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label htmlFor="gap-subject" className="block text-sm font-medium text-text-primary mb-1.5">
                Subject
              </label>
              <select
                id="gap-subject"
                value={subjectId}
                onChange={(e) => setSubjectId(e.target.value)}
                className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)]/90 px-3 py-2.5 text-sm text-white outline-none focus:border-indigo-400"
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="gap-syllabus" className="block text-sm font-medium text-text-primary mb-1.5">
                Syllabus PDF
              </label>
              <select
                id="gap-syllabus"
                value={syllabusDocId}
                onChange={(e) => setSyllabusDocId(e.target.value)}
                className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)]/90 px-3 py-2.5 text-sm text-white outline-none focus:border-indigo-400"
              >
                {syllabusDocs.length === 0 ? (
                  <option value="">No syllabus PDFs uploaded for this subject</option>
                ) : (
                  syllabusDocs.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.title} ({d.page_count}p)
                    </option>
                  ))
                )}
              </select>
            </div>

            <div className="md:col-span-2">
              <p className="text-sm font-medium text-text-primary mb-2">
                Select Notes PDFs to Compare
              </p>
              {noteDocs.length === 0 ? (
                <p className="text-xs text-text-muted rounded-lg border border-dashed border-border-token p-3">
                  No notes PDFs uploaded for this subject yet. Upload notes in Study Materials.
                </p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {noteDocs.map((nd) => {
                    const checked = selectedNoteIds.includes(nd.id);
                    return (
                      <label
                        key={nd.id}
                        className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-xs cursor-pointer transition ${
                          checked
                            ? "border-indigo-300 dark:border-indigo-500/40 bg-indigo-100 dark:bg-indigo-500/15 text-indigo-800 dark:text-indigo-200"
                            : "border-border-token bg-[var(--glass-bg-subtle)] text-text-muted"
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => handleToggleNote(nd.id)}
                          className="accent-indigo-500"
                        />
                        <span>{nd.title}</span>
                      </label>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="md:col-span-2 flex flex-wrap gap-3 pt-1">
              <button
                type="button"
                onClick={handleExtractTopics}
                disabled={!syllabusDocId || isExtracting}
                className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-4 py-2 text-sm font-medium text-text-primary hover:border-indigo-300 dark:border-indigo-500/40 disabled:opacity-50 cursor-pointer"
              >
                {isExtracting ? "Extracting..." : "1. Extract & Edit Topics"}
              </button>
              <button
                type="button"
                onClick={handleRunAnalysis}
                disabled={!syllabusDocId || selectedNoteIds.length === 0 || isAnalyzing}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50 cursor-pointer"
              >
                {isAnalyzing ? "Analyzing Coverage..." : "2. Run Gap Analysis"}
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Editable Extracted Topics */}
      {editableUnits.length > 0 && (
        <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-text-primary">
              Review & Edit Extracted Topics
            </h3>
            <span className="text-xs text-text-muted">
              {editableUnits.length} {editableUnits.length === 1 ? "unit" : "units"}
            </span>
          </div>

          <div className="space-y-4">
            {editableUnits.map((unit, uIdx) => (
              <div key={`${unit.unit_name}-${uIdx}`} className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <h4 className="text-sm font-semibold text-indigo-700 dark:text-indigo-300">
                    {unit.unit_name}
                  </h4>
                  <button
                    type="button"
                    onClick={() => handleAddTopic(uIdx)}
                    className="rounded-md border border-border-token px-2.5 py-1 text-xs text-text-muted hover:text-text-primary cursor-pointer"
                  >
                    + Add Topic
                  </button>
                </div>

                <div className="space-y-2">
                  {unit.topics.map((topic, tIdx) => (
                    <div key={tIdx} className="flex items-center gap-2">
                      <input
                        type="text"
                        value={topic}
                        onChange={(e) =>
                          handleUpdateTopicText(uIdx, tIdx, e.target.value)
                        }
                        className="flex-1 rounded-lg border border-border-token glass-surface px-3 py-1.5 text-xs text-text-primary outline-none focus:border-indigo-400"
                      />
                      <button
                        type="button"
                        onClick={() => handleRemoveTopic(uIdx, tIdx)}
                        aria-label={`Remove ${topic}`}
                        className="rounded-md px-2 py-1 text-xs text-rose-400 hover:bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 cursor-pointer"
                      >
                        Remove
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Active Analysis Results */}
      {activeAnalysis && (
        <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border-token pb-4">
            <div>
              <p className="text-xs uppercase tracking-wider text-indigo-700 dark:text-indigo-700 dark:text-indigo-300">
                Analysis Report ({activeAnalysis.method_used})
              </p>
              <h3 className="mt-1 text-lg font-semibold text-text-primary">
                {activeAnalysis.syllabus_title} &mdash;{" "}
                {activeAnalysis.overall_coverage}% Overall Coverage
              </h3>
            </div>

            <div className="flex flex-wrap gap-2 text-xs">
              <span className="rounded-md border border-emerald-300 dark:border-emerald-500/30 bg-emerald-100 dark:bg-emerald-100 dark:bg-emerald-500/15 px-2.5 py-1 text-emerald-800 dark:text-emerald-300">
                Covered: {activeAnalysis.covered_count}
              </span>
              <span className="rounded-md border border-amber-300 dark:border-amber-500/35 bg-amber-100 dark:bg-amber-100 dark:bg-amber-500/15 px-2.5 py-1 text-amber-800 dark:text-amber-300">
                Partial: {activeAnalysis.partial_count}
              </span>
              <span className="rounded-md border border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 px-2.5 py-1 text-rose-800 dark:text-rose-300">
                Missing: {activeAnalysis.missing_count}
              </span>
            </div>
          </div>

          {/* Unit-wise Coverage Visualization */}
          {activeAnalysis.unit_summary?.length > 0 && (
            <div className="space-y-3">
              <h4 className="text-sm font-semibold text-text-primary">
                Unit-wise Coverage
              </h4>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {activeAnalysis.unit_summary.map((u) => (
                  <div key={u.unit_name} className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4">
                    <div className="flex items-center justify-between text-xs mb-2">
                      <span className="font-medium text-text-primary truncate pr-2">
                        {u.unit_name}
                      </span>
                      <span className="font-semibold text-indigo-700 dark:text-indigo-300">
                        {u.coverage_percent}%
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--glass-bg-subtle)]">
                      <div
                        className="h-full bg-indigo-500"
                        style={{ width: `${Math.min(100, u.coverage_percent)}%` }}
                      />
                    </div>
                    <p className="mt-2 text-[11px] text-text-muted">
                      {u.covered} covered &middot; {u.partial} partial &middot; {u.missing} missing
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Topic Filter & Breakdown */}
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-sm font-semibold text-text-primary">
                Topic-by-Topic Breakdown
              </h4>
              <div className="flex gap-1.5 text-xs">
                {["all", "covered", "partial", "missing"].map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => setTopicFilter(f)}
                    className={`rounded-md px-2.5 py-1 capitalize cursor-pointer ${
                      topicFilter === f
                        ? "bg-indigo-600 text-white"
                        : "border border-border-token bg-[var(--glass-bg-subtle)] text-text-muted"
                    }`}
                  >
                    {f}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-3">
              {filteredTopics.map((t) => (
                <article key={t.id} className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="text-[11px] text-text-muted">{t.unit_name}</p>
                      <h5 className="text-sm font-semibold text-white">
                        {t.topic_name}
                      </h5>
                    </div>
                    <span
                      className={`rounded-md border px-2 py-0.5 text-xs font-medium capitalize ${
                        STATUS_BADGES[t.status] || ""
                      }`}
                    >
                      {t.status} ({Math.round(t.coverage_score * 100)}%)
                    </span>
                  </div>

                  {t.recommendation && (
                    <p className="mt-2 text-xs text-text-muted">
                      {t.recommendation}
                    </p>
                  )}

                  {t.matched_references?.length > 0 && (
                    <div className="mt-3 space-y-1.5">
                      {t.matched_references.map((ref, idx) => (
                        <div
                          key={idx}
                          className="rounded-lg border border-border-token glass-surface px-3 py-2 text-xs"
                        >
                          <span className="font-medium text-indigo-700 dark:text-indigo-300">
                            {ref.document_title} &middot; Page {ref.page_number}
                          </span>
                          <p className="mt-1 text-text-muted">{ref.excerpt}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </article>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* Saved Analyses History */}
      {savedAnalyses.length > 0 && (
        <section className="rounded-2xl border border-border-token glass-surface p-6">
          <h3 className="text-base font-semibold text-text-primary mb-3">
            Saved Gap Analyses
          </h3>
          <div className="space-y-2">
            {savedAnalyses.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] px-4 py-3 text-sm"
              >
                <div>
                  <p className="font-medium text-text-primary">
                    {item.subject_name}: {item.syllabus_title}
                  </p>
                  <p className="text-xs text-text-muted">
                    {item.overall_coverage}% coverage &middot; {item.total_topics} topics &middot;{" "}
                    {new Date(item.created_at).toLocaleDateString()}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={async () => {
                      const res = await getSyllabusAnalysis(item.id);
                      setActiveAnalysis(res.analysis);
                    }}
                    className="rounded-md border border-indigo-300 dark:border-indigo-500/40 bg-indigo-100 dark:bg-indigo-100 dark:bg-indigo-500/15 px-3 py-1 text-xs font-medium text-indigo-700 dark:text-indigo-300 cursor-pointer"
                  >
                    Open Report
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await deleteSyllabusAnalysis(item.id);
                      if (activeAnalysis?.id === item.id) setActiveAnalysis(null);
                      setSavedAnalyses((prev) =>
                        prev.filter((a) => a.id !== item.id)
                      );
                    }}
                    className="rounded-md border border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 px-3 py-1 text-xs font-medium text-rose-800 dark:text-rose-300 cursor-pointer"
                  >
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
