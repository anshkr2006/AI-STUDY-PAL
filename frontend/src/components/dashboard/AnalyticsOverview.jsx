import { m } from "framer-motion";
import { useNavigate } from "react-router-dom";
import { listItem, staggerContainer } from "../../lib/motion";
import { AnimatedNumber, GlassCard, ProgressBar, Skeleton } from "../ui";
import { EmptyStateCard } from "./EmptyStateCard";
import { NavIcon } from "./NavIcon";

export function AnalyticsOverview({ user, data, isLoading, error, onRefresh }) {
  const navigate = useNavigate();

  if (isLoading) {
    return (
      <div className="space-y-6" aria-busy="true" aria-label="Loading academic analytics">
        <Skeleton className="h-[118px] w-full rounded-3xl" />
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[0, 1, 2, 3].map((idx) => (
            <Skeleton key={idx} className="h-[108px] w-full rounded-2xl" />
          ))}
        </div>
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Skeleton className="h-[280px] w-full rounded-2xl" />
          <Skeleton className="h-[280px] w-full rounded-2xl" />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div role="alert" className="rounded-2xl border border-rose-500/40 bg-rose-500/10 p-6 text-center text-sm text-rose-300">
        <p>{error}</p>
        <button
          type="button"
          onClick={onRefresh}
          className="mt-3 rounded-lg border border-rose-400/40 px-3 py-1.5 text-xs cursor-pointer"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!data) return null;

  const {
    totals,
    syllabus_coverage_avg,
    subject_progress,
    quiz_trends,
    weak_concepts,
    strong_concepts,
    plan_completion,
    revision_summary,
    upcoming_exams,
    recommended_next_task,
    recent_activity,
  } = data;

  return (
    <div className="space-y-6">
      {/* Welcome & Recommended Next Task */}
      <GlassCard elevated className="rounded-3xl p-6 sm:p-7">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-accent-text">
              Performance Analytics Overview
            </p>
            <h2 className="mt-1.5 font-display text-xl sm:text-2xl font-bold text-text-primary">
              Welcome, {user?.name}
            </h2>
            <p className="mt-1.5 text-sm text-text-muted">
              {totals.subjects > 0
                ? `Tracking ${totals.subjects} subject(s), ${totals.documents} study material(s), and ${totals.quizzes_completed} completed quiz(zes).`
                : "Add your courses in My Subjects to start building your academic profile."}
            </p>
          </div>

          {recommended_next_task && (
            <button
              type="button"
              onClick={() => navigate(recommended_next_task.route)}
              className="self-start lg:self-auto rounded-2xl border border-accent/35 bg-accent-soft px-4 py-2.5 text-left hover:border-accent/60 transition cursor-pointer"
            >
              <p className="text-[10px] font-semibold uppercase tracking-wider text-accent-text">
                Recommended Next Task
              </p>
              <p className="mt-0.5 text-xs font-medium text-text-primary">
                {(() => {
                  const words = String(recommended_next_task.title || "").trim().split(/\s+/);
                  const last = words.pop() || "";
                  return (
                    <>
                      {words.length > 0 ? `${words.join(" ")} ` : ""}
                      <span className="inline-flex items-center gap-1 whitespace-nowrap">
                        {last}
                        <span aria-hidden="true">&rarr;</span>
                      </span>
                    </>
                  );
                })()}
              </p>
            </button>
          )}
        </div>
      </GlassCard>

      {/* Top KPI Cards (equal-height grid) */}
      <m.div
        variants={staggerContainer}
        initial="hidden"
        animate="visible"
        className="grid grid-cols-2 items-stretch gap-4 lg:grid-cols-4"
      >
        <m.div variants={listItem} className="h-full">
          <GlassCard hover className="flex h-full min-h-[108px] flex-col justify-between p-4">
            <p className="text-xs text-text-muted">Registered Subjects</p>
            <p className="mt-1 font-display text-2xl font-bold text-text-primary">
              <AnimatedNumber value={totals.subjects} />
            </p>
          </GlassCard>
        </m.div>
        <m.div variants={listItem} className="h-full">
          <GlassCard hover className="flex h-full min-h-[108px] flex-col justify-between p-4">
            <p className="text-xs text-text-muted">Avg. Syllabus Coverage</p>
            <p className="mt-1 font-display text-2xl font-bold text-accent-text">
              {syllabus_coverage_avg !== null ? (
                <AnimatedNumber value={syllabus_coverage_avg} suffix="%" decimals={1} />
              ) : (
                "—"
              )}
            </p>
          </GlassCard>
        </m.div>
        <m.div variants={listItem} className="h-full">
          <GlassCard hover className="flex h-full min-h-[108px] flex-col justify-between p-4">
            <p
              className="text-xs text-text-muted cursor-help"
              title="Completion across all your study plans"
              aria-label="Overall plan completion: Completion across all your study plans"
            >
              Overall plan completion
            </p>
            <p className="mt-1 font-display text-2xl font-bold text-emerald-700 dark:text-emerald-400">
              {plan_completion.percent !== null ? (
                <AnimatedNumber value={plan_completion.percent} suffix="%" />
              ) : (
                "—"
              )}
            </p>
          </GlassCard>
        </m.div>
        <m.div variants={listItem} className="h-full">
          <GlassCard hover className="flex h-full min-h-[108px] flex-col justify-between p-4">
            <p className="text-xs text-text-muted">Revision Due Today</p>
            <div>
              <p className="mt-1 font-display text-2xl font-bold text-amber-700 dark:text-amber-400">
                <AnimatedNumber value={revision_summary.due_today} />
              </p>
              <p className="text-[11px] text-text-muted">
                {revision_summary.total_cards} total cards
              </p>
            </div>
          </GlassCard>
        </m.div>
      </m.div>

      {/* Subject-wise Progress & Quiz Accuracy Trends */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <GlassCard className="p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-base font-bold text-text-primary">
              Subject-wise Progress
            </h3>
            <button
              type="button"
              onClick={() => navigate("/dashboard/subjects")}
              className="text-xs font-medium text-accent-text hover:text-accent-text-hover cursor-pointer"
            >
              Manage Subjects
            </button>
          </div>

          {subject_progress.length === 0 ? (
            <EmptyStateCard
              title="No subjects enrolled"
              description="Add your university courses in My Subjects to track syllabus coverage and quiz accuracy."
              icon={<NavIcon id="subjects" />}
              actionLabel="Add your first subject"
              onAction={() => navigate("/dashboard/subjects")}
            />
          ) : (
            <div className="space-y-3">
              {subject_progress.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => navigate(`/dashboard/subjects/${s.id}`)}
                  className="w-full rounded-2xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 text-left hover:border-accent/40 transition cursor-pointer space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-sm font-semibold text-text-primary">
                      {s.name}
                    </span>
                    <span className="shrink-0 text-xs text-text-muted">
                      {s.document_count} docs
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div>
                      <div className="flex justify-between text-text-muted mb-1">
                        <span>Syllabus</span>
                        <span className="text-accent-text font-medium">
                          {s.syllabus_coverage !== null ? `${s.syllabus_coverage}%` : "Not analyzed"}
                        </span>
                      </div>
                      <ProgressBar value={s.syllabus_coverage ?? 0} tone="accent" className="h-1.5 w-full" />
                    </div>
                    <div>
                      <div className="flex justify-between text-text-muted mb-1">
                        <span>Quiz Acc.</span>
                        <span className="text-emerald-800 dark:text-emerald-300 font-medium">
                          {s.quiz_accuracy !== null ? `${s.quiz_accuracy}%` : "No quizzes"}
                        </span>
                      </div>
                      <ProgressBar value={s.quiz_accuracy ?? 0} tone="success" className="h-1.5 w-full" />
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </GlassCard>

        <GlassCard className="p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-base font-bold text-text-primary">
              Quiz Accuracy Trends
            </h3>
            <button
              type="button"
              onClick={() => navigate("/dashboard/quizzes")}
              className="text-xs font-medium text-accent-text hover:text-accent-text-hover cursor-pointer"
            >
              Take Quiz
            </button>
          </div>

          {quiz_trends.length === 0 ? (
            <EmptyStateCard
              title="No quiz attempts yet"
              description="Complete topic quizzes in Practice & Quizzes to see your real accuracy trend."
              icon={<NavIcon id="quizzes" />}
              actionLabel="Go to Practice & Quizzes"
              onAction={() => navigate("/dashboard/quizzes")}
            />
          ) : (
            <div className="space-y-3">
              {quiz_trends.map((q) => (
                <div key={q.id} className="space-y-1.5">
                  <div className="flex justify-between text-xs">
                    <span className="text-text-primary font-medium truncate pr-2">
                      {q.subject_name ? `${q.subject_name}: ` : ""}{q.topic_name}
                    </span>
                    <span className="text-accent-text font-semibold">
                      {q.score_percent}%
                    </span>
                  </div>
                  <ProgressBar value={q.score_percent} tone="accent" className="h-2 w-full" />
                </div>
              ))}
            </div>
          )}
        </GlassCard>
      </div>

      {/* Weak & Strong Concepts + Upcoming Exams */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <GlassCard className="p-6 space-y-3">
          <h3 className="font-display text-base font-bold text-text-primary">Weak Concepts</h3>
          {weak_concepts.length === 0 ? (
            <p className="text-xs text-text-muted">
              No weak concepts flagged yet (topics below 60% accuracy appear here).
            </p>
          ) : (
            <ul className="space-y-2">
              {weak_concepts.map((c) => (
                <li
                  key={`${c.subject_id}-${c.topic_name}`}
                  className="flex justify-between rounded-xl border border-rose-200 bg-rose-100 px-3 py-2 text-xs font-medium text-rose-800 dark:border-rose-500/30 dark:bg-rose-500/15 dark:text-rose-200"
                >
                  <span className="truncate pr-2">{c.subject_name ? `${c.subject_name}: ` : ""}{c.topic_name}</span>
                  <span className="shrink-0">{c.accuracy_percent}%</span>
                </li>
              ))}
            </ul>
          )}
        </GlassCard>

        <GlassCard className="p-6 space-y-3">
          <h3 className="font-display text-base font-bold text-text-primary">Strong Concepts</h3>
          {strong_concepts.length === 0 ? (
            <p className="text-xs text-text-muted">
              Topics with 80%+ quiz accuracy across at least 3 questions will appear here.
            </p>
          ) : (
            <ul className="space-y-2">
              {strong_concepts.map((c) => (
                <li
                  key={`${c.subject_id}-${c.topic_name}`}
                  className="flex justify-between rounded-xl border border-emerald-200 bg-emerald-100 px-3 py-2 text-xs font-medium text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200"
                >
                  <span className="truncate pr-2">{c.subject_name ? `${c.subject_name}: ` : ""}{c.topic_name}</span>
                  <span className="shrink-0">{c.accuracy_percent}%</span>
                </li>
              ))}
            </ul>
          )}
        </GlassCard>

        <GlassCard className="p-6 space-y-3">
          <h3 className="font-display text-base font-bold text-text-primary">Upcoming Exams</h3>
          {upcoming_exams.length === 0 ? (
            <p className="text-xs text-text-muted">
              Create a schedule in Study Planner to track upcoming exam dates.
            </p>
          ) : (
            <ul className="space-y-2">
              {upcoming_exams.map((ex) => (
                <li
                  key={ex.plan_id}
                  className="flex items-center justify-between gap-2 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-xs"
                >
                  <span className="text-text-primary font-medium truncate">{ex.title}</span>
                  <span className="shrink-0 rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-800 dark:bg-amber-500/20 dark:text-amber-200">
                    {ex.days_remaining}d left
                  </span>
                </li>
              ))}
            </ul>
          )}
        </GlassCard>
      </div>

      {/* Recent Academic Activity */}
      <GlassCard className="p-6">
        <h3 className="font-display text-base font-bold text-text-primary mb-4">
          Recent Academic Activity
        </h3>
        {recent_activity.length === 0 ? (
          <EmptyStateCard
            title="No recent study activity"
            description="Added subjects, uploaded PDFs, completed quizzes, and viva sessions will appear here."
            icon={<NavIcon id="materials" />}
          />
        ) : (
          <ul className="divide-y divide-border-token rounded-2xl border border-border-token bg-[var(--glass-bg-subtle)]">
            {recent_activity.map((act, idx) => (
              <li
                key={idx}
                className="flex items-center justify-between gap-3 px-4 py-3 text-xs"
              >
                <button
                  type="button"
                  onClick={() => navigate(act.route)}
                  className="text-left text-text-primary hover:text-accent-text cursor-pointer truncate"
                >
                  {act.label}
                </button>
                <span className="shrink-0 text-text-muted">
                  {new Date(act.timestamp).toLocaleDateString()}
                </span>
              </li>
            ))}
          </ul>
        )}
      </GlassCard>
    </div>
  );
}
