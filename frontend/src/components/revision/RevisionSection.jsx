import { useCallback, useEffect, useState } from "react";
import { Skeleton } from "../ui";
import { AiOptInBar } from "../ui/AiOptInBar";
import { useSyllabusTopicOptions } from "../../hooks/useSyllabusTopicOptions";
import {
  createRevisionCard,
  deleteRevisionCard,
  generateRevisionCards,
  getRevisionQueue,
  reviewRevisionCard,
} from "../../api/revision";
import { listSubjects } from "../../api/subjects";
import { EmptyStateCard } from "../dashboard/EmptyStateCard";
import { NavIcon } from "../dashboard/NavIcon";

export function RevisionSection() {
  const [subjects, setSubjects] = useState([]);
  const [queue, setQueue] = useState({
    due_today: [],
    upcoming: [],
    total_cards: 0,
    history: [],
  });
  const [flippedMap, setFlippedMap] = useState({});

  const [subjectId, setSubjectId] = useState("");
  const [topicName, setTopicName] = useState("");
  const [frontPrompt, setFrontPrompt] = useState("");
  const [backAnswer, setBackAnswer] = useState("");

  const [isLoading, setIsLoading] = useState(true);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [useGemini, setUseGemini] = useState(false);
  const topicOptions = useSyllabusTopicOptions(subjectId);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [subjRes, qRes] = await Promise.all([
        listSubjects(),
        getRevisionQueue(),
      ]);
      const subjList = subjRes.subjects || [];
      setSubjects(subjList);
      setQueue(qRes);
      if (subjList.length > 0 && !subjectId) {
        setSubjectId(String(subjList[0].id));
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load revision queue."
      );
    } finally {
      setIsLoading(false);
    }
  }, [subjectId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleGenerate = async () => {
    if (!subjectId || !topicName.trim()) {
      setError("Select a subject and enter a topic name to generate flashcards.");
      return;
    }
    setError("");
    setNotice("");
    setIsBusy(true);
    try {
      const res = await generateRevisionCards({
        subject_id: Number(subjectId),
        topic_name: topicName.trim(),
        count: 3,
        use_external_ai: useGemini,
        external_consent: useGemini,
      });
      setNotice(res.message);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleCreateManual = async (e) => {
    e.preventDefault();
    if (!subjectId || !topicName.trim() || !frontPrompt.trim() || !backAnswer.trim()) {
      setError("Fill in subject, topic, front prompt, and back answer.");
      return;
    }
    setError("");
    setNotice("");
    setIsBusy(true);
    try {
      await createRevisionCard({
        subject_id: Number(subjectId),
        topic_name: topicName.trim(),
        front_prompt: frontPrompt.trim(),
        back_answer: backAnswer.trim(),
      });
      setFrontPrompt("");
      setBackAnswer("");
      setNotice("Flashcard added to today's revision queue.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create card.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleReview = async (cardId, quality) => {
    setError("");
    const res = await reviewRevisionCard(cardId, quality);
    setNotice(
      `Reviewed! Next review scheduled for ${res.card.next_review_date} (interval: ${res.card.interval_days}d).`
    );
    await loadData();
  };

  if (isLoading) {
    return (
      <div className="space-y-4" role="status" aria-busy="true" aria-label="Loading Smart Revision">
        <span className="sr-only">Loading Smart Revision...</span>
        <Skeleton className="h-36 w-full rounded-2xl" />
        <Skeleton className="h-64 w-full rounded-2xl" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold text-text-primary">
              Smart Revision System (SM-2)
            </h2>
            <p className="mt-1 text-sm text-text-muted">
              Spaced-repetition flashcards grounded in your study materials with
              adaptive intervals.
            </p>
          </div>
          <div className="flex gap-2 text-xs">
            <span className="rounded-md border border-amber-300 dark:border-amber-500/35 bg-amber-100 dark:bg-amber-100 dark:bg-amber-500/15 px-2.5 py-1 text-amber-800 dark:text-amber-300">
              Due Today: {queue.due_today.length}
            </span>
            <span className="rounded-md border border-indigo-300 dark:border-indigo-500/40 bg-indigo-100 dark:bg-indigo-100 dark:bg-indigo-500/15 px-2.5 py-1 text-indigo-700 dark:text-indigo-300">
              Upcoming: {queue.upcoming.length}
            </span>
          </div>
        </div>

        {error && (
          <div role="alert" className="rounded-lg border border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 px-4 py-3 text-sm text-rose-800 dark:text-rose-300">
            {error}
          </div>
        )}
        {notice && (
          <div role="status" className="rounded-lg border border-emerald-300 dark:border-emerald-500/30 bg-emerald-100 dark:bg-emerald-100 dark:bg-emerald-500/15 px-4 py-3 text-sm text-emerald-800 dark:text-emerald-300">
            {notice}
          </div>
        )}

        {subjects.length === 0 ? (
          <EmptyStateCard
            title="No subjects available"
            description="Create a subject in My Subjects before creating or generating flashcards."
            icon={<NavIcon id="revision" />}
          />
        ) : (
          <form onSubmit={handleCreateManual} className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <select
              value={subjectId}
              onChange={(e) => setSubjectId(e.target.value)}
              aria-label="Revision subject"
              className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
            >
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
            <div className="flex gap-2">
              <input
                type="text"
                list="revision-topic-suggestions"
                placeholder="Topic (e.g. BCNF)"
                value={topicName}
                onChange={(e) => setTopicName(e.target.value)}
                className="flex-1 rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
              />
              <datalist id="revision-topic-suggestions">
                {topicOptions.map((t) => (
                  <option key={t} value={t} />
                ))}
              </datalist>
              <button
                type="button"
                onClick={handleGenerate}
                disabled={isBusy}
                className="rounded-lg border border-indigo-300 dark:border-indigo-500/40 bg-indigo-100 dark:bg-indigo-500/15 px-3 py-2 text-xs font-medium text-indigo-800 dark:text-indigo-200 hover:bg-indigo-500/25 cursor-pointer"
              >
                Auto-Generate
              </button>
            </div>
            <input
              type="text"
              placeholder="Front prompt / question"
              value={frontPrompt}
              onChange={(e) => setFrontPrompt(e.target.value)}
              className="rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
            />
            <div className="flex gap-2">
              <input
                type="text"
                placeholder="Back answer / key concept"
                value={backAnswer}
                onChange={(e) => setBackAnswer(e.target.value)}
                className="flex-1 rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-sm text-text-primary"
              />
              <button
                type="submit"
                disabled={isBusy}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-500 cursor-pointer"
              >
                Add Card
              </button>
            </div>
          </form>
        )}
        {subjects.length > 0 && (
          <AiOptInBar
            enabled={useGemini}
            onToggle={setUseGemini}
            label="Use Gemini for unique flashcards (sends relevant note excerpts)"
          />
        )}
      </section>

      {/* Today's Queue */}
      <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl space-y-4">
        <h3 className="text-base font-semibold text-text-primary">
          Today&apos;s Revision Queue ({queue.due_today.length})
        </h3>
        {queue.due_today.length === 0 ? (
          <EmptyStateCard
            title="All caught up for today"
            description="No flashcards are due right now. Add cards above or check your upcoming schedule below."
            icon={<NavIcon id="revision" />}
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {queue.due_today.map((card) => {
              const flipped = Boolean(flippedMap[card.id]);
              return (
                <article
                  key={card.id}
                  className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-5 flex flex-col justify-between gap-4"
                >
                  <div>
                    <div className="flex items-center justify-between text-xs text-text-muted">
                      <span className="text-indigo-700 dark:text-indigo-300 font-medium">
                        {card.subject_name} &middot; {card.topic_name}
                      </span>
                      <button
                        type="button"
                        onClick={async () => {
                          await deleteRevisionCard(card.id);
                          loadData();
                        }}
                        className="text-rose-700 dark:text-rose-300 hover:text-rose-800 dark:hover:text-rose-200 cursor-pointer"
                      >
                        Delete
                      </button>
                    </div>
                    <p className="mt-3 text-sm font-medium text-text-primary">
                      {card.front_prompt}
                    </p>
                    {flipped && (
                      <div className="mt-3 rounded-lg border border-indigo-300 dark:border-indigo-500/40 bg-indigo-100 dark:bg-indigo-100 dark:bg-indigo-500/15 p-3 text-xs text-indigo-100">
                        {card.back_answer}
                      </div>
                    )}
                  </div>

                  {!flipped ? (
                    <button
                      type="button"
                      onClick={() =>
                        setFlippedMap((p) => ({ ...p, [card.id]: true }))
                      }
                      className="rounded-lg border border-border-token glass-surface px-3 py-2 text-xs font-medium text-text-primary hover:border-indigo-300 dark:border-indigo-500/40 cursor-pointer"
                    >
                      Show Answer
                    </button>
                  ) : (
                    <div className="grid grid-cols-4 gap-1.5 text-xs">
                      <button
                        type="button"
                        onClick={() => handleReview(card.id, 1)}
                        className="rounded bg-rose-500/20 py-1.5 text-rose-800 dark:text-rose-300 hover:bg-rose-500/30 cursor-pointer"
                      >
                        Again
                      </button>
                      <button
                        type="button"
                        onClick={() => handleReview(card.id, 3)}
                        className="rounded bg-amber-500/20 py-1.5 text-amber-800 dark:text-amber-300 hover:bg-amber-500/30 cursor-pointer"
                      >
                        Hard
                      </button>
                      <button
                        type="button"
                        onClick={() => handleReview(card.id, 4)}
                        className="rounded bg-indigo-500/20 py-1.5 text-indigo-700 dark:text-indigo-300 hover:bg-indigo-500/30 cursor-pointer"
                      >
                        Good
                      </button>
                      <button
                        type="button"
                        onClick={() => handleReview(card.id, 5)}
                        className="rounded bg-emerald-500/20 py-1.5 text-emerald-800 dark:text-emerald-300 hover:bg-emerald-500/30 cursor-pointer"
                      >
                        Easy
                      </button>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        )}
      </section>

      {/* Upcoming Schedule & History */}
      {(queue.upcoming.length > 0 || queue.history.length > 0) && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <section className="rounded-2xl border border-border-token glass-surface p-6 space-y-2">
            <h3 className="text-base font-semibold text-text-primary">
              Upcoming Revision Schedule
            </h3>
            {queue.upcoming.slice(0, 6).map((c) => (
              <div
                key={c.id}
                className="flex items-center justify-between rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3.5 py-2 text-xs"
              >
                <span className="text-text-primary truncate pr-2">
                  {c.topic_name}: {c.front_prompt}
                </span>
                <span className="shrink-0 text-indigo-700 dark:text-indigo-300">
                  {c.next_review_date} ({c.interval_days}d)
                </span>
              </div>
            ))}
          </section>

          <section className="rounded-2xl border border-border-token glass-surface p-6 space-y-2">
            <h3 className="text-base font-semibold text-text-primary">
              Recent Revision History
            </h3>
            {queue.history.slice(0, 6).map((h) => (
              <div
                key={h.id}
                className="flex items-center justify-between rounded-lg border border-border-token bg-[var(--glass-bg-subtle)] px-3.5 py-2 text-xs"
              >
                <span className="text-text-primary">
                  {h.topic_name} &middot; Quality {h.quality}/5
                </span>
                <span className="text-text-muted">
                  Next: +{h.new_interval_days}d
                </span>
              </div>
            ))}
          </section>
        </div>
      )}
    </div>
  );
}
