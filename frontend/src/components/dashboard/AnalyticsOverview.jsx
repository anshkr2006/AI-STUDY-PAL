import { useNavigate } from "react-router-dom";
import { AnimatedProgressBar, NumberTicker } from "../motion/ScrollPrimitives";
import { EmptyStateCard } from "./EmptyStateCard";
import { NavIcon } from "./NavIcon";

export function AnalyticsOverview({ user, data, isLoading, error, onRefresh }) {
  const navigate = useNavigate();

  if (isLoading) {
    return (
      <div className="space-y-6 animate-pulse" aria-busy="true" aria-label="Loading academic analytics">
        <div className="h-28 rounded-2xl border border-slate-800 bg-slate-900/60" />
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[0, 1, 2, 3].map((idx) => (
            <div key={idx} className="h-24 rounded-2xl border border-slate-800 bg-slate-900/60" />
          ))}
        </div>
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="h-56 rounded-2xl border border-slate-800 bg-slate-900/60" />
          <div className="h-56 rounded-2xl border border-slate-800 bg-slate-900/60" />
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
      <section className="rounded-2xl border border-slate-800 bg-gradient-to-r from-slate-900 via-slate-900 to-indigo-950/40 p-6 sm:p-7 shadow-xl">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-indigo-400">
              Performance Analytics Overview
            </p>
            <h2 className="mt-1.5 text-xl sm:text-2xl font-semibold text-white">
              Welcome, {user?.name}
            </h2>
            <p className="mt-1.5 text-sm text-slate-400">
              {totals.subjects > 0
                ? `Tracking ${totals.subjects} subject(s), ${totals.documents} study material(s), and ${totals.quizzes_completed} completed quiz(zes).`
                : "Add your courses in My Subjects to start building your academic profile."}
            </p>
          </div>

          {recommended_next_task && (
            <button
              type="button"
              onClick={() => navigate(recommended_next_task.route)}
              className="self-start lg:self-auto rounded-xl border border-indigo-500/40 bg-indigo-500/15 px-4 py-2.5 text-left hover:bg-indigo-500/25 transition cursor-pointer"
            >
              <p className="text-[10px] font-semibold uppercase tracking-wider text-indigo-300">
                Recommended Next Task
              </p>
              <p className="mt-0.5 text-xs font-medium text-white">
                {recommended_next_task.title} &rarr;
              </p>
            </button>
          )}
        </div>
      </section>

      {/* Top KPI Cards (real metrics or meaningful N/A) */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-800 bg-[#111827] p-4 transition duration-150 hover:border-[#6366F1]/40">
          <p className="text-xs text-[#A1A9BC]">Registered Subjects</p>
          <p className="mt-1 font-display text-2xl font-bold text-white">
            <NumberTicker value={totals.subjects} />
          </p>
        </div>
        <div className="rounded-2xl border border-slate-800 bg-[#111827] p-4 transition duration-150 hover:border-[#6366F1]/40">
          <p className="text-xs text-[#A1A9BC]">Avg. Syllabus Coverage</p>
          <p className="mt-1 font-display text-2xl font-bold text-[#A78BFA]">
            {syllabus_coverage_avg !== null ? (
              <NumberTicker value={syllabus_coverage_avg} suffix="%" decimals={1} />
            ) : (
              "—"
            )}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-800 bg-[#111827] p-4 transition duration-150 hover:border-[#6366F1]/40">
          <p className="text-xs text-[#A1A9BC]">Study Plan Completion</p>
          <p className="mt-1 font-display text-2xl font-bold text-[#34D399]">
            {plan_completion.percent !== null ? (
              <NumberTicker value={plan_completion.percent} suffix="%" />
            ) : (
              "—"
            )}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-800 bg-[#111827] p-4 transition duration-150 hover:border-[#6366F1]/40">
          <p className="text-xs text-[#A1A9BC]">Revision Due Today</p>
          <p className="mt-1 font-display text-2xl font-bold text-amber-300">
            <NumberTicker value={revision_summary.due_today} />
          </p>
          <p className="text-[11px] text-slate-500">
            {revision_summary.total_cards} total cards
          </p>
        </div>
      </div>

      {/* Subject-wise Progress & Quiz Accuracy Trends */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 shadow-lg space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-white">
              Subject-wise Progress
            </h3>
            <button
              type="button"
              onClick={() => navigate("/dashboard/subjects")}
              className="text-xs font-medium text-indigo-400 hover:text-indigo-300 cursor-pointer"
            >
              Manage Subjects
            </button>
          </div>

          {subject_progress.length === 0 ? (
            <EmptyStateCard
              title="No subjects enrolled"
              description="Add your university courses in My Subjects to track syllabus coverage and quiz accuracy."
              icon={<NavIcon id="subjects" />}
            />
          ) : (
            <div className="space-y-3">
              {subject_progress.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => navigate(`/dashboard/subjects/${s.id}`)}
                  className="w-full rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-left hover:border-indigo-500/40 transition cursor-pointer space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-sm font-medium text-white">
                      {s.name}
                    </span>
                    <span className="text-xs text-slate-400">
                      {s.document_count} docs
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div>
                      <div className="flex justify-between text-slate-400 mb-1">
                        <span>Syllabus</span>
                        <span className="text-indigo-300">
                          {s.syllabus_coverage !== null ? `${s.syllabus_coverage}%` : "Not analyzed"}
                        </span>
                      </div>
                      <AnimatedProgressBar
                        percent={s.syllabus_coverage ?? 0}
                        className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden"
                        barClassName="h-full w-full origin-left rounded-full bg-indigo-500"
                      />
                    </div>
                    <div>
                      <div className="flex justify-between text-slate-400 mb-1">
                        <span>Quiz Acc.</span>
                        <span className="text-emerald-300">
                          {s.quiz_accuracy !== null ? `${s.quiz_accuracy}%` : "No quizzes"}
                        </span>
                      </div>
                      <AnimatedProgressBar
                        percent={s.quiz_accuracy ?? 0}
                        className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden"
                        barClassName="h-full w-full origin-left rounded-full bg-emerald-500"
                      />
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 shadow-lg space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-white">
              Quiz Accuracy Trends
            </h3>
            <button
              type="button"
              onClick={() => navigate("/dashboard/quizzes")}
              className="text-xs font-medium text-indigo-400 hover:text-indigo-300 cursor-pointer"
            >
              Take Quiz
            </button>
          </div>

          {quiz_trends.length === 0 ? (
            <EmptyStateCard
              title="No quiz attempts yet"
              description="Complete topic quizzes in Practice & Quizzes to see your real accuracy trend."
              icon={<NavIcon id="quizzes" />}
            />
          ) : (
            <div className="space-y-2.5">
              {quiz_trends.map((q) => (
                <div key={q.id} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-300 truncate pr-2">
                      {q.topic_name}
                    </span>
                    <span className="text-indigo-300 font-medium">
                      {q.score_percent}%
                    </span>
                  </div>
                  <div className="h-2 w-full rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className="h-full bg-violet-500"
                      style={{ width: `${q.score_percent}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Weak & Strong Concepts + Upcoming Exams */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 space-y-3">
          <h3 className="text-base font-semibold text-white">Weak Concepts</h3>
          {weak_concepts.length === 0 ? (
            <p className="text-xs text-slate-400">
              No weak concepts flagged yet (topics below 60% accuracy appear here).
            </p>
          ) : (
            <ul className="space-y-2">
              {weak_concepts.map((c) => (
                <li
                  key={c.topic_name}
                  className="flex justify-between rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200"
                >
                  <span>{c.topic_name}</span>
                  <span>{c.accuracy_percent}%</span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 space-y-3">
          <h3 className="text-base font-semibold text-white">Strong Concepts</h3>
          {strong_concepts.length === 0 ? (
            <p className="text-xs text-slate-400">
              Topics with 80%+ quiz accuracy will appear here.
            </p>
          ) : (
            <ul className="space-y-2">
              {strong_concepts.map((c) => (
                <li
                  key={c.topic_name}
                  className="flex justify-between rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200"
                >
                  <span>{c.topic_name}</span>
                  <span>{c.accuracy_percent}%</span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 space-y-3">
          <h3 className="text-base font-semibold text-white">Upcoming Exams</h3>
          {upcoming_exams.length === 0 ? (
            <p className="text-xs text-slate-400">
              Create a schedule in Study Planner to track upcoming exam dates.
            </p>
          ) : (
            <ul className="space-y-2">
              {upcoming_exams.map((ex) => (
                <li
                  key={ex.plan_id}
                  className="flex justify-between rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs"
                >
                  <span className="text-slate-200 truncate pr-2">{ex.title}</span>
                  <span className="shrink-0 text-amber-300">
                    {ex.days_remaining}d left
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Recent Academic Activity */}
      <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 shadow-lg">
        <h3 className="text-base font-semibold text-white mb-4">
          Recent Academic Activity
        </h3>
        {recent_activity.length === 0 ? (
          <EmptyStateCard
            title="No recent study activity"
            description="Added subjects, uploaded PDFs, completed quizzes, and viva sessions will appear here."
            icon={<NavIcon id="materials" />}
          />
        ) : (
          <ul className="divide-y divide-slate-800/80 rounded-xl border border-slate-800 bg-slate-950/60">
            {recent_activity.map((act, idx) => (
              <li
                key={idx}
                className="flex items-center justify-between gap-3 px-4 py-3 text-xs"
              >
                <button
                  type="button"
                  onClick={() => navigate(act.route)}
                  className="text-left text-slate-200 hover:text-indigo-300 cursor-pointer"
                >
                  {act.label}
                </button>
                <span className="shrink-0 text-slate-500">
                  {new Date(act.timestamp).toLocaleDateString()}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
