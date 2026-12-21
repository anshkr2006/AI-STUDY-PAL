import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { NewtonCradleLoader } from "../ui/NewtonCradleLoader";
import { Skeleton } from "../ui";
import { AiOptInBar } from "../ui/AiOptInBar";
import { useAuth } from "../../context/AuthContext";
import { useSyllabusTopicOptions } from "../../hooks/useSyllabusTopicOptions";
import {
  createManualQuestion,
  listQuizAttempts,
  startQuiz,
  submitQuiz,
} from "../../api/quizzes";
import { listSubjects } from "../../api/subjects";
import { useRouteContextParams } from "../../hooks/useRouteContextParams";
import { EmptyStateCard } from "../dashboard/EmptyStateCard";
import { NavIcon } from "../dashboard/NavIcon";
import { WeaknessPanel } from "./WeaknessPanel";

export function QuizzesSection() {
  const navigate = useNavigate();
  const [mistakeBanner, setMistakeBanner] = useState(null);
  const { user } = useAuth();
  const [subjects, setSubjects] = useState([]);
  const [attempts, setAttempts] = useState([]);
  const [topicAccuracy, setTopicAccuracy] = useState([]);

  const [subjectId, setSubjectId] = useState("");
  const [topicName, setTopicName] = useState("");

  useRouteContextParams({
    subjects,
    onApplySubject: (id) => setSubjectId(id),
    onApplyTopic: (t) => setTopicName(t),
  });
  const [difficulty, setDifficulty] = useState(
    user?.preferences?.default_quiz_difficulty || "medium"
  );
  const [questionCount, setQuestionCount] = useState(5);
  const [timeLimitMin, setTimeLimitMin] = useState(5);

  const [activeAttempt, setActiveAttempt] = useState(null);
  const [selectedAnswers, setSelectedAnswers] = useState({});
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [reviewFilterIncorrect, setReviewFilterIncorrect] = useState(false);

  const [showAddQuestion, setShowAddQuestion] = useState(false);
  const [manualForm, setManualForm] = useState({
    topic_name: "",
    difficulty: "medium",
    question_text: "",
    opt0: "",
    opt1: "",
    opt2: "",
    opt3: "",
    correct_index: 0,
    explanation: "",
  });

  const [isLoading, setIsLoading] = useState(true);
  const [isStarting, setIsStarting] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [useGemini, setUseGemini] = useState(false);
  const topicOptions = useSyllabusTopicOptions(subjectId);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [subjRes, attRes] = await Promise.all([
        listSubjects(),
        listQuizAttempts(),
      ]);
      const subjList = subjRes.subjects || [];
      setSubjects(subjList);
      setAttempts(attRes.attempts || []);
      setTopicAccuracy(attRes.topic_accuracy || []);
      if (subjList.length > 0 && !subjectId) {
        setSubjectId(String(subjList[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load quizzes.");
    } finally {
      setIsLoading(false);
    }
  }, [subjectId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Quiz countdown timer
  useEffect(() => {
    if (!activeAttempt || activeAttempt.status !== "in_progress") return undefined;
    if (secondsLeft <= 0) return undefined;
    const timer = setInterval(() => {
      setSecondsLeft((prev) => Math.max(0, prev - 1));
    }, 1000);
    return () => clearInterval(timer);
  }, [activeAttempt, secondsLeft]);

  const handleStartQuiz = async (e) => {
    e.preventDefault();
    if (!subjectId || !topicName.trim()) {
      setError("Please select a subject and enter a topic name.");
      return;
    }
    setError("");
    setNotice("");
    setIsStarting(true);
    try {
      const res = await startQuiz({
        subject_id: Number(subjectId),
        topic_name: topicName.trim(),
        difficulty,
        count: Number(questionCount),
        time_limit_seconds: Number(timeLimitMin) * 60,
        use_external_ai: useGemini,
        external_consent: useGemini,
      });
      setActiveAttempt(res.attempt);
      setSelectedAnswers({});
      setSecondsLeft(res.attempt.time_limit_seconds);
      setReviewFilterIncorrect(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to start quiz.");
    } finally {
      setIsStarting(false);
    }
  };

  const handleSubmitQuiz = async () => {
    if (!activeAttempt) return;
    setIsSubmitting(true);
    setError("");
    try {
      const elapsed = Math.max(0, activeAttempt.time_limit_seconds - secondsLeft);
      const res = await submitQuiz(activeAttempt.id, {
        answers: selectedAnswers,
        durationSeconds: elapsed,
      });
      setActiveAttempt(res.attempt);
      setNotice(`Quiz submitted! Score: ${res.attempt.score_percent}%`);
      if (res.mistake_summary) {
        setMistakeBanner(res.mistake_summary);
      } else {
        setMistakeBanner(null);
      }
      const attRes = await listQuizAttempts();
      setAttempts(attRes.attempts || []);
      setTopicAccuracy(attRes.topic_accuracy || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit quiz.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleAddManualQuestion = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await createManualQuestion({
        subject_id: Number(subjectId),
        topic_name: manualForm.topic_name.trim(),
        difficulty: manualForm.difficulty,
        question_text: manualForm.question_text.trim(),
        options: [
          manualForm.opt0.trim(),
          manualForm.opt1.trim(),
          manualForm.opt2.trim(),
          manualForm.opt3.trim(),
        ],
        correct_index: Number(manualForm.correct_index),
        explanation: manualForm.explanation.trim(),
      });
      setShowAddQuestion(false);
      setNotice("Manual question added to your question bank.");
      setManualForm({
        topic_name: "",
        difficulty: "medium",
        question_text: "",
        opt0: "",
        opt1: "",
        opt2: "",
        opt3: "",
        correct_index: 0,
        explanation: "",
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add question.");
    }
  };

  if (isLoading) {
    return (
      <div className="space-y-4" role="status" aria-busy="true" aria-label="Loading Practice and Quizzes">
        <span className="sr-only">Loading Practice &amp; Quizzes...</span>
        <Skeleton className="h-44 w-full rounded-2xl" />
        <Skeleton className="h-60 w-full rounded-2xl" />
      </div>
    );
  }

  const formatTimer = (secs) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  };

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-xl font-semibold text-text-primary">
              Practice &amp; Quizzes
            </h2>
            <p className="mt-1 text-sm text-text-muted">
              Take timed, topic-specific quizzes grounded in your study
              materials or manual question bank.
            </p>
          </div>
          {subjects.length > 0 && (
            <button
              type="button"
              onClick={() => setShowAddQuestion(true)}
              className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3.5 py-2 text-xs font-medium text-text-primary hover:border-accent/35 cursor-pointer"
            >
              + Add Bank Question
            </button>
          )}
        </div>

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
              description="Create a subject in My Subjects and upload study materials before starting a quiz."
              icon={<NavIcon id="quizzes" />}
            />
          </div>
        ) : (
          <form onSubmit={handleStartQuiz} className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <div>
              <label htmlFor="quiz-subject" className="block text-xs font-medium text-text-muted mb-1">
                Subject
              </label>
              <select
                id="quiz-subject"
                value={subjectId}
                onChange={(e) => setSubjectId(e.target.value)}
                className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="quiz-topic" className="block text-xs font-medium text-text-muted mb-1">
                Topic
              </label>
              <input
                id="quiz-topic"
                type="text"
                list="quiz-topic-suggestions"
                required
                value={topicName}
                onChange={(e) => setTopicName(e.target.value)}
                placeholder="e.g. Normalization"
                className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
              />
              <datalist id="quiz-topic-suggestions">
                {topicOptions.map((t) => (
                  <option key={t} value={t} />
                ))}
              </datalist>
            </div>

            <div>
              <label htmlFor="quiz-difficulty" className="block text-xs font-medium text-text-muted mb-1">
                Difficulty
              </label>
              <select
                id="quiz-difficulty"
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
                className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
              >
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </div>

            <div>
              <label htmlFor="quiz-count" className="block text-xs font-medium text-text-muted mb-1">
                Questions / Timer (min)
              </label>
              <div className="flex gap-2">
                <input
                  id="quiz-count"
                  type="number"
                  min={1}
                  max={20}
                  value={questionCount}
                  onChange={(e) => setQuestionCount(e.target.value)}
                  className="w-1/2 rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-2.5 py-2 text-sm text-text-primary"
                />
                <input
                  aria-label="Time limit in minutes"
                  type="number"
                  min={1}
                  max={60}
                  value={timeLimitMin}
                  onChange={(e) => setTimeLimitMin(e.target.value)}
                  className="w-1/2 rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-2.5 py-2 text-sm text-text-primary"
                />
              </div>
            </div>

            <div className="flex items-end">
              <button
                type="submit"
                disabled={isStarting}
                className="w-full rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover disabled:opacity-50 cursor-pointer"
              >
                {isStarting ? "Preparing..." : "Start Quiz"}
              </button>
            </div>
          </form>
        )}
        {isStarting && (
          <div className="mt-4 pt-4 border-t border-border-token">
            <NewtonCradleLoader
              size="sm"
              label="Generating practice quiz..."
              description="Building grounded questions and plausible distractors."
            />
          </div>
        )}
        {subjects.length > 0 && (
          <div className="mt-4">
            <AiOptInBar
              enabled={useGemini}
              onToggle={setUseGemini}
              label="Use Gemini for conceptual MCQs (sends relevant note excerpts)"
            />
          </div>
        )}
      </section>

      {/* Active Quiz or Graded Review */}
      {activeAttempt && (
        <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border-token pb-4">
            <div>
              <p className="text-xs uppercase tracking-wider text-accent-text">
                {activeAttempt.subject_name} &middot; {activeAttempt.difficulty}
              </p>
              <h3 className="text-lg font-semibold text-text-primary">
                Quiz: {activeAttempt.topic_name}
              </h3>
            </div>

            {activeAttempt.status === "in_progress" ? (
              <span className="rounded-lg border border-amber-300 dark:border-amber-500/35 bg-amber-100 dark:bg-amber-100 dark:bg-amber-500/15 px-3 py-1.5 text-sm font-mono font-semibold text-amber-800 dark:text-amber-300">
                Time Left: {formatTimer(secondsLeft)}
              </span>
            ) : (
              <div className="flex items-center gap-3">
                <span className="rounded-lg border border-emerald-300 dark:border-emerald-500/30 bg-emerald-100 dark:bg-emerald-100 dark:bg-emerald-500/15 px-3 py-1.5 text-sm font-semibold text-emerald-800 dark:text-emerald-300">
                  Score: {activeAttempt.correct_count}/{activeAttempt.total_questions} ({activeAttempt.score_percent}%)
                </span>
                <label className="inline-flex items-center gap-1.5 text-xs text-text-muted cursor-pointer">
                  <input
                    type="checkbox"
                    checked={reviewFilterIncorrect}
                    onChange={(e) => setReviewFilterIncorrect(e.target.checked)}
                    className="accent-[#073DF3]"
                  />
                  <span>Incorrect only</span>
                </label>
              </div>
            )}
          </div>

          {activeAttempt.status === "submitted" && mistakeBanner && (
            <div
              role="status"
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-accent/25 bg-accent-soft px-4 py-3 text-xs text-text-primary"
            >
              <span>
                {mistakeBanner.total_mistakes_saved > 0
                  ? `${mistakeBanner.total_mistakes_saved} incorrect/skipped answer(s) saved to your Mistake Notebook (${mistakeBanner.new_mistakes} new, ${mistakeBanner.updated_mistakes} repeated).`
                  : "Great job! No incorrect answers from this quiz needed to be saved."}
              </span>
              <button
                type="button"
                onClick={() => navigate("/dashboard/mistakes")}
                className="font-semibold text-accent-text hover:underline cursor-pointer shrink-0"
              >
                Open Mistake Notebook &rarr;
              </button>
            </div>
          )}

          <div className="space-y-4">
            {activeAttempt.items
              .filter(
                (item) =>
                  activeAttempt.status !== "submitted" ||
                  !reviewFilterIncorrect ||
                  !item.is_correct
              )
              .map((item, idx) => {
                const q = item.question;
                const isSubmitted = activeAttempt.status === "submitted";
                return (
                  <article
                    key={item.response_id}
                    className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 space-y-3"
                  >
                    <p className="text-sm font-medium text-text-primary">
                      {idx + 1}. {q.question_text}
                    </p>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      {q.options.map((opt, optIdx) => {
                        const selected = selectedAnswers[q.id] === optIdx || item.selected_index === optIdx;
                        const isCorrectOpt = isSubmitted && q.correct_index === optIdx;
                        const isWrongSelected = isSubmitted && selected && q.correct_index !== optIdx;

                        return (
                          <button
                            key={optIdx}
                            type="button"
                            disabled={isSubmitted}
                            onClick={() =>
                              setSelectedAnswers((prev) => ({
                                ...prev,
                                [q.id]: optIdx,
                              }))
                            }
                            className={`rounded-lg border px-3.5 py-2 text-left text-xs transition ${
                              isCorrectOpt
                                ? "border-emerald-500 bg-emerald-100 dark:bg-emerald-500/15 text-emerald-800 dark:text-emerald-200"
                                : isWrongSelected
                                ? "border-rose-500 bg-rose-100 dark:bg-rose-500/15 text-rose-800 dark:text-rose-200"
                                : selected
                                ? "border-accent bg-accent-soft text-accent-text font-semibold"
                                : "border-border-token glass-surface text-text-muted hover:border-border-token"
                            } ${isSubmitted ? "cursor-default" : "cursor-pointer"}`}
                          >
                            {opt}
                          </button>
                        );
                      })}
                    </div>

                    {isSubmitted && q.explanation && (
                      <div className="rounded-lg border border-border-token glass-surface px-3 py-2 text-xs text-text-muted">
                        <span className="font-semibold text-accent-text">
                          Explanation:{" "}
                        </span>
                        {q.explanation}
                      </div>
                    )}
                  </article>
                );
              })}
          </div>

          {activeAttempt.status === "in_progress" && (
            <div className="flex justify-end">
              <button
                type="button"
                onClick={handleSubmitQuiz}
                disabled={isSubmitting}
                className="rounded-lg bg-accent px-5 py-2.5 text-sm font-medium text-white hover:bg-accent-hover disabled:opacity-50 cursor-pointer"
              >
                {isSubmitting ? "Grading..." : "Submit Quiz"}
              </button>
            </div>
          )}
        </section>
      )}

      {/* Adaptive Weakness Detection & Prerequisite Diagnostics */}
      <WeaknessPanel
        subjectId={subjectId}
        refreshKey={attempts.length}
        onSelectPracticeTopic={(topic, diff) => {
          setTopicName(topic);
          setDifficulty(diff || "easy");
        }}
      />

      {/* Topic-wise Accuracy & Attempt History */}
      {(topicAccuracy.length > 0 || attempts.length > 0) && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <section className="rounded-2xl border border-border-token glass-surface p-6 space-y-3">
            <h3 className="text-base font-semibold text-text-primary">
              Topic-wise Accuracy
            </h3>
            {topicAccuracy.map((t) => (
              <div key={`${t.subject_id}-${t.topic_name}`} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="text-text-primary">{t.subject_name ? `${t.subject_name}: ` : ""}{t.topic_name}</span>
                  <span className="text-accent-text font-medium">
                    {t.accuracy_percent}% ({t.attempts} attempts)
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-[var(--glass-bg-subtle)] overflow-hidden">
                  <div
                    className="h-full bg-accent"
                    style={{ width: `${t.accuracy_percent}%` }}
                  />
                </div>
              </div>
            ))}
          </section>

          <section className="rounded-2xl border border-border-token glass-surface p-6 space-y-3">
            <h3 className="text-base font-semibold text-text-primary">
              Recent Quiz Attempts
            </h3>
            <div className="space-y-2">
              {attempts.slice(0, 6).map((a) => (
                <div
                  key={a.id}
                  className="flex items-center justify-between rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] px-4 py-2.5 text-xs"
                >
                  <div>
                    <p className="font-medium text-text-primary">
                      {a.topic_name} ({a.difficulty})
                    </p>
                    <p className="text-text-muted">
                      {a.subject_name} &middot; {a.correct_count}/{a.total_questions} ({a.score_percent}%)
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setActiveAttempt(a)}
                    className="rounded border border-accent/35 bg-accent-soft px-2.5 py-1 text-accent-text cursor-pointer"
                  >
                    Review
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {/* Manual Question Modal */}
      {showAddQuestion && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[var(--glass-bg-subtle)] backdrop-blur-xs"
            onClick={() => setShowAddQuestion(false)}
            aria-hidden="true"
          />
          <form
            onSubmit={handleAddManualQuestion}
            role="dialog"
            aria-modal="true"
            className="relative z-10 w-full max-w-lg rounded-2xl border border-border-token glass-surface p-6 shadow-2xl space-y-3"
          >
            <h3 className="text-lg font-semibold text-text-primary">
              Add Question to Bank
            </h3>
            <div className="grid grid-cols-2 gap-3">
              <input
                required
                placeholder="Topic name"
                value={manualForm.topic_name}
                onChange={(e) =>
                  setManualForm((p) => ({ ...p, topic_name: e.target.value }))
                }
                className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
              />
              <select
                value={manualForm.difficulty}
                onChange={(e) =>
                  setManualForm((p) => ({ ...p, difficulty: e.target.value }))
                }
                className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
              >
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </div>
            <textarea
              required
              rows={2}
              placeholder="Question text"
              value={manualForm.question_text}
              onChange={(e) =>
                setManualForm((p) => ({ ...p, question_text: e.target.value }))
              }
              className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
            />
            <div className="grid grid-cols-2 gap-2">
              {["opt0", "opt1", "opt2", "opt3"].map((key, idx) => (
                <input
                  key={key}
                  required
                  placeholder={`Option ${idx + 1}`}
                  value={manualForm[key]}
                  onChange={(e) =>
                    setManualForm((p) => ({ ...p, [key]: e.target.value }))
                  }
                  className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-1.5 text-sm text-text-primary"
                />
              ))}
            </div>
            <div className="grid grid-cols-3 gap-2 items-center">
              <label className="text-xs text-text-muted">Correct Option:</label>
              <select
                value={manualForm.correct_index}
                onChange={(e) =>
                  setManualForm((p) => ({
                    ...p,
                    correct_index: Number(e.target.value),
                  }))
                }
                className="col-span-2 rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-1.5 text-sm text-text-primary"
              >
                <option value={0}>Option 1</option>
                <option value={1}>Option 2</option>
                <option value={2}>Option 3</option>
                <option value={3}>Option 4</option>
              </select>
            </div>
            <textarea
              required
              rows={2}
              placeholder="Explanation for the correct answer"
              value={manualForm.explanation}
              onChange={(e) =>
                setManualForm((p) => ({ ...p, explanation: e.target.value }))
              }
              className="w-full rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowAddQuestion(false)}
                className="rounded-lg border border-border-token px-4 py-2 text-sm text-text-muted cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover cursor-pointer"
              >
                Save Question
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
