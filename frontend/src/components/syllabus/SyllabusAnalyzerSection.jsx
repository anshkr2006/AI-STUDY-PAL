import { ChevronDown, ChevronRight } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { NewtonCradleLoader } from "../ui/NewtonCradleLoader";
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
import { useRouteContextParams } from "../../hooks/useRouteContextParams";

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

  useRouteContextParams({
    subjects,
    onApplySubject: useCallback((id) => setSubjectId(id), []),
  });
  const [selectedNoteIds, setSelectedNoteIds] = useState([]);

  const [editableUnits, setEditableUnits] = useState([]);
  const [showTopicEditor, setShowTopicEditor] = useState(true);
  const [expandedUnits, setExpandedUnits] = useState({});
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
      if (subjList.length > 0) {
        setSubjectId(previous => previous || String(subjList[0].id));
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load analyzer data."
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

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
  }, [noteDocs, syllabusDocs]);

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
      setShowTopicEditor(true);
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
      setShowTopicEditor(false);
      setNotice("Gap analysis completed and saved.");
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
              <label htmlFor="gap-syllabus" className="block text-sm font-medium text-text-primary mb-1.5">
                Syllabus PDF
              </label>
              <select
                id="gap-syllabus"
                value={syllabusDocId}
                onChange={(e) => setSyllabusDocId(e.target.value)}
                className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)]/90 px-3 py-2.5 text-sm text-text-primary outline-none focus:border-accent"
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
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-text-muted rounded-xl border border-dashed border-border-strong bg-[var(--glass-bg-subtle)] p-3.5">
                  <span>No notes PDFs uploaded for this subject yet. Upload lecture notes with type &ldquo;Notes / Study Material&rdquo;.</span>
                  <a
                    href="/dashboard/materials"
                    className="font-semibold text-accent-text hover:underline shrink-0"
                  >
                    Go to Study Materials &rarr;
                  </a>
                </div>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {noteDocs.map((nd) => {
                    const checked = selectedNoteIds.includes(nd.id);
                    return (
                      <label
                        key={nd.id}
                        className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-xs cursor-pointer transition ${
                          checked
                            ? "border-accent/35 bg-accent-soft text-accent-text"
                            : "border-border-token bg-[var(--glass-bg-subtle)] text-text-muted"
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => handleToggleNote(nd.id)}
                          className="accent-[#073DF3]"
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
                className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-4 py-2 text-sm font-medium text-text-primary hover:border-accent/35 disabled:opacity-50 cursor-pointer"
              >
                {isExtracting ? "Extracting..." : "1. Extract & Edit Topics"}
              </button>
              <button
                type="button"
                onClick={handleRunAnalysis}
                disabled={!syllabusDocId || selectedNoteIds.length === 0 || isAnalyzing}
                className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover disabled:opacity-50 cursor-pointer"
              >
                {isAnalyzing ? "Analyzing Coverage..." : "2. Run Gap Analysis"}
              </button>
            </div>
          </div>
        )}
      </section>

      {(isExtracting || isAnalyzing) && (
        <section className="rounded-2xl border border-border-token glass-surface p-8 shadow-xl">
          <NewtonCradleLoader
            label={isExtracting ? "Extracting syllabus topics..." : "Analyzing syllabus coverage..."}
            description={
              isExtracting
                ? "Parsing units, headings, and canonical topics from your PDF."
                : "Comparing lecture notes and references against your syllabus."
            }
          />
        </section>
      )}

      {/* Editable Extracted Topics */}
      {editableUnits.length > 0 && (
        <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl space-y-4">
          <div className="flex items-center justify-between">
            <button
              type="button"
              onClick={() => setShowTopicEditor((v) => !v)}
              aria-expanded={showTopicEditor}
              className="inline-flex items-center gap-2 text-base font-semibold text-text-primary cursor-pointer"
            >
              {showTopicEditor ? (
                <ChevronDown className="h-4 w-4 text-text-muted" aria-hidden="true" />
              ) : (
                <ChevronRight className="h-4 w-4 text-text-muted" aria-hidden="true" />
              )}
              Review &amp; Edit Extracted Topics
            </button>
            <span className="text-xs text-text-muted">
              {editableUnits.length} {editableUnits.length === 1 ? "unit" : "units"}
            </span>
          </div>

          {showTopicEditor && (
          <div className="space-y-4">
            {editableUnits.map((unit, uIdx) => (
              <div key={`${unit.unit_name}-${uIdx}`} className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <h4 className="text-sm font-semibold text-accent-text">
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
                        className="flex-1 rounded-lg border border-border-token glass-surface px-3 py-1.5 text-xs text-text-primary outline-none focus:border-accent"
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
          )}
        </section>
      )}

      {/* Active Analysis Results */}
      {activeAnalysis && (
        <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border-token pb-4">
            <div>
              <p className="text-xs uppercase tracking-wider text-accent-text">
                Coverage Analysis Report
              </p>
              <h3 className="mt-1 text-lg font-semibold text-text-primary">
                {activeAnalysis.syllabus_title} &mdash;{" "}
                {activeAnalysis.overall_coverage}% Weighted Coverage
              </h3>
              <p className="mt-0.5 text-xs text-text-muted">
                Weighted score reflects partial topic credit across your notes; topic badges below show exact counts.
              </p>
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
                      <span className="font-semibold text-accent-text">
                        {u.coverage_percent}%
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--glass-bg-subtle)]">
                      <div
                        className="h-full bg-accent"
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
                        ? "bg-accent text-white"
                        : "border border-border-token bg-[var(--glass-bg-subtle)] text-text-muted"
                    }`}
                  >
                    {f}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-3">
              {Array.from(
                filteredTopics.reduce((map, t) => {
                  const key = t.unit_name || "General";
                  if (!map.has(key)) map.set(key, []);
                  map.get(key).push(t);
                  return map;
                }, new Map())
              ).map(([unitName, unitTopics]) => {
                const isExpanded = expandedUnits[unitName] ?? true;
                return (
                  <div
                    key={unitName}
                    className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] overflow-hidden"
                  >
                    <button
                      type="button"
                      onClick={() =>
                        setExpandedUnits((prev) => ({ ...prev, [unitName]: !isExpanded }))
                      }
                      aria-expanded={isExpanded}
                      className="flex w-full items-center justify-between px-4 py-2.5 text-xs font-semibold text-text-primary hover:bg-[var(--glass-bg-subtle)] cursor-pointer"
                    >
                      <span>{unitName}</span>
                      <span className="inline-flex items-center gap-2 text-text-muted font-normal">
                        {unitTopics.length} {unitTopics.length === 1 ? "topic" : "topics"}
                        {isExpanded ? (
                          <ChevronDown className="h-4 w-4" aria-hidden="true" />
                        ) : (
                          <ChevronRight className="h-4 w-4" aria-hidden="true" />
                        )}
                      </span>
                    </button>
                    {isExpanded && (
                      <div className="border-t border-border-token p-3 space-y-2.5">
                        {unitTopics.map((t) => (
                          <article key={t.id} className="rounded-xl border border-border-token glass-surface p-4">
                            <div className="flex flex-wrap items-start justify-between gap-2">
                              <h5 className="text-sm font-semibold text-text-primary">
                                {t.topic_name}
                              </h5>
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

                            {t.status !== "missing" && t.matched_references?.length > 0 && (
                              <div className="mt-3 space-y-1.5">
                                {t.matched_references.map((ref, idx) => (
                                  <div
                                    key={idx}
                                    className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-xs"
                                  >
                                    <span className="font-medium text-accent-text">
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
                    )}
                  </div>
                );
              })}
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
                      setError("");
                      setNotice("");
                      const res = await getSyllabusAnalysis(item.id);
                      const reportSubjectId = res.analysis?.subject_id ?? item.subject_id;
                      if (reportSubjectId != null) {
                        setSubjectId(String(reportSubjectId));
                      }
                      setActiveAnalysis(res.analysis);
                    }}
                    className="rounded-md border border-accent/35 bg-accent-soft px-3 py-1 text-xs font-medium text-accent-text cursor-pointer"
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
