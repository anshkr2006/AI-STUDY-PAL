import { useCallback, useEffect, useState } from "react";
import { Skeleton } from "../ui";
import { AiOptInBar } from "../ui/AiOptInBar";
import { useSyllabusTopicOptions } from "../../hooks/useSyllabusTopicOptions";
import { listSubjects } from "../../api/subjects";
import {
  completeVivaSession,
  listVivaSessions,
  startVivaSession,
  submitVivaAnswer,
} from "../../api/viva";
import { EmptyStateCard } from "../dashboard/EmptyStateCard";
import { NavIcon } from "../dashboard/NavIcon";

export function VivaSection() {
  const [subjects, setSubjects] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [activeSession, setActiveSession] = useState(null);

  const [subjectId, setSubjectId] = useState("");
  const [topicName, setTopicName] = useState("");
  const [difficulty, setDifficulty] = useState("medium");
  const [answerText, setAnswerText] = useState("");

  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [useGemini, setUseGemini] = useState(false);
  const topicOptions = useSyllabusTopicOptions(subjectId);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [subjRes, sessRes] = await Promise.all([
        listSubjects(),
        listVivaSessions(),
      ]);
      const subjList = subjRes.subjects || [];
      setSubjects(subjList);
      setSessions(sessRes.sessions || []);
      if (subjList.length > 0 && !subjectId) {
        setSubjectId(String(subjList[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load AI Viva.");
    } finally {
      setIsLoading(false);
    }
  }, [subjectId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleStart = async (e) => {
    e.preventDefault();
    if (!subjectId || !topicName.trim()) {
      setError("Select a subject and enter a topic.");
      return;
    }
    setError("");
    setIsSubmitting(true);
    try {
      const res = await startVivaSession({
        subject_id: Number(subjectId),
        topic_name: topicName.trim(),
        difficulty,
      });
      setActiveSession(res.session);
      setAnswerText("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start viva.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleAnswer = async (e) => {
    e.preventDefault();
    if (!activeSession || !answerText.trim()) return;
    setError("");
    setIsSubmitting(true);
    try {
      const res = await submitVivaAnswer(activeSession.id, answerText.trim(), {
        useExternalAi: useGemini,
        externalConsent: useGemini,
      });
      setActiveSession(res.session);
      setAnswerText("");
      const hist = await listVivaSessions();
      setSessions(hist.sessions || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to evaluate answer.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleFinishEarly = async () => {
    if (!activeSession) return;
    const res = await completeVivaSession(activeSession.id);
    setActiveSession(res.session);
    const hist = await listVivaSessions();
    setSessions(hist.sessions || []);
  };

  if (isLoading) {
    return (
      <div className="space-y-4" role="status" aria-busy="true" aria-label="Loading AI Viva Simulator">
        <span className="sr-only">Loading AI Viva Simulator...</span>
        <Skeleton className="h-40 w-full rounded-2xl" />
        <Skeleton className="h-56 w-full rounded-2xl" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl">
        <h2 className="text-xl font-semibold text-text-primary">AI Viva Simulator</h2>
        <p className="mt-1 text-sm text-text-muted">
          Interactive one-question-at-a-time oral exam practice with rubric
          scoring and prerequisite follow-ups.
        </p>

        {error && (
          <div role="alert" className="mt-4 rounded-lg border border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 px-4 py-3 text-sm text-rose-800 dark:text-rose-300">
            {error}
          </div>
        )}

        {subjects.length === 0 ? (
          <div className="mt-5">
            <EmptyStateCard
              title="No subjects available"
              description="Add a subject in My Subjects before starting a viva session."
              icon={<NavIcon id="viva" />}
            />
          </div>
        ) : (
          <form onSubmit={handleStart} className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-4">
            <select
              value={subjectId}
              onChange={(e) => setSubjectId(e.target.value)}
              aria-label="Viva subject"
              className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
            >
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
            <input
              type="text"
              list="viva-topic-suggestions"
              required
              placeholder="Topic (e.g. BCNF)"
              value={topicName}
              onChange={(e) => setTopicName(e.target.value)}
              className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
            />
            <datalist id="viva-topic-suggestions">
              {topicOptions.map((t) => (
                <option key={t} value={t} />
              ))}
            </datalist>
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              aria-label="Viva difficulty"
              className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
            >
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
            <button
              type="submit"
              disabled={isSubmitting}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50 cursor-pointer"
            >
              Start Viva
            </button>
          </form>
        )}
        {subjects.length > 0 && (
          <div className="mt-4">
            <AiOptInBar
              enabled={useGemini}
              onToggle={setUseGemini}
              label="Use Gemini rubric grading (sends answer & note excerpt)"
            />
          </div>
        )}
      </section>

      {activeSession && (
        <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border-token pb-4">
            <div>
              <p className="text-xs uppercase tracking-wider text-indigo-700 dark:text-indigo-700 dark:text-indigo-300">
                {activeSession.subject_name} &middot; {activeSession.difficulty}
              </p>
              <h3 className="text-lg font-semibold text-text-primary">
                Viva: {activeSession.topic_name}
              </h3>
            </div>
            {activeSession.status === "in_progress" ? (
              <button
                type="button"
                onClick={handleFinishEarly}
                className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-1.5 text-xs text-text-muted hover:text-text-primary cursor-pointer"
              >
                Finish &amp; View Report
              </button>
            ) : (
              <span className="rounded-md border border-emerald-300 dark:border-emerald-500/30 bg-emerald-100 dark:bg-emerald-100 dark:bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-800 dark:text-emerald-300">
                Final Score: {activeSession.overall_score}/10 ({activeSession.clarity_assessment})
              </span>
            )}
          </div>

          <p className="text-xs text-text-muted">{activeSession.evaluation_note}</p>

          <div className="space-y-4">
            {activeSession.turns.map((turn) => (
              <div
                key={turn.id}
                className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 space-y-2.5"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-indigo-700 dark:text-indigo-300">
                    Question {turn.turn_number}
                    {turn.is_prerequisite_check ? " · Prerequisite Check" : ""}
                  </span>
                  {turn.score !== null && (
                    <span className="rounded bg-[var(--glass-bg-subtle)] px-2 py-0.5 text-text-primary">
                      {turn.score}/10 ({turn.clarity_label})
                    </span>
                  )}
                </div>

                <p className="text-sm font-medium text-text-primary">
                  {turn.question_text}
                </p>

                {turn.student_answer ? (
                  <div className="space-y-2 pt-1">
                    <p className="rounded-lg border border-border-token glass-surface p-3 text-xs text-text-primary">
                      <span className="font-semibold text-text-muted">Your Answer: </span>
                      {turn.student_answer}
                    </p>
                    <p className="text-xs text-indigo-800 dark:text-indigo-200">{turn.feedback}</p>
                    {turn.reference_answer && (
                      <p className="text-xs text-text-muted">
                        <span className="font-semibold text-text-muted">
                          Reference Grounding
                          {turn.source_reference
                            ? ` (${turn.source_reference.document_title}, p. ${turn.source_reference.page_number})`
                            : ""}
                          :{" "}
                        </span>
                        {turn.reference_answer}
                      </p>
                    )}
                  </div>
                ) : (
                  <form onSubmit={handleAnswer} className="space-y-2 pt-2">
                    <textarea
                      rows={3}
                      required
                      value={answerText}
                      onChange={(e) => setAnswerText(e.target.value)}
                      placeholder="Type your explanation clearly..."
                      className="w-full rounded-lg border border-border-token glass-surface px-3.5 py-2 text-sm text-white outline-none focus:border-indigo-400"
                    />
                    <button
                      type="submit"
                      disabled={isSubmitting}
                      className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-500 disabled:opacity-50 cursor-pointer"
                    >
                      {isSubmitting ? "Evaluating..." : "Submit Answer"}
                    </button>
                  </form>
                )}
              </div>
            ))}
          </div>

          {activeSession.final_summary && (
            <div className="rounded-xl border border-indigo-300 dark:border-indigo-500/40 bg-indigo-100 dark:bg-indigo-100 dark:bg-indigo-500/15 p-4 text-sm text-indigo-800 dark:text-indigo-200">
              {activeSession.final_summary}
            </div>
          )}
        </section>
      )}

      {sessions.length > 0 && (
        <section className="rounded-2xl border border-border-token glass-surface p-6 space-y-2">
          <h3 className="text-base font-semibold text-text-primary">Viva History</h3>
          {sessions.map((s) => (
            <div
              key={s.id}
              className="flex items-center justify-between rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] px-4 py-2.5 text-xs"
            >
              <div>
                <p className="font-medium text-text-primary">
                  {s.topic_name} ({s.difficulty})
                </p>
                <p className="text-text-muted">
                  {s.subject_name} &middot; {s.status}
                  {s.overall_score !== null ? ` · ${s.overall_score}/10` : ""}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setActiveSession(s)}
                className="rounded border border-indigo-300 dark:border-indigo-500/40 bg-indigo-100 dark:bg-indigo-100 dark:bg-indigo-500/15 px-2.5 py-1 text-indigo-700 dark:text-indigo-300 cursor-pointer"
              >
                Open
              </button>
            </div>
          ))}
        </section>
      )}
    </div>
  );
}
