import { m } from "framer-motion";
import { ArrowUpRight, BookOpenCheck, CheckCircle2, FileUp, Sparkles, Target } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { listPlans, updatePlanTaskStatus } from "../../api/planner";
import { listItem, staggerContainer } from "../../lib/motion";
import {
  BlueprintButton,
  BlueprintPanel,
  BlueprintProgress,
  BlueprintStat,
} from "../blueprint/BlueprintPrimitives";
import { AnimatedNumber, Skeleton } from "../ui";
import { EmptyStateCard } from "./EmptyStateCard";
import { NavIcon } from "./NavIcon";
import { ReadinessSummaryCard } from "../readiness/ReadinessSummaryCard";

function getGreetingPrefix() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

function getFirstName(name) {
  if (!name || typeof name !== "string") return "Student";
  return name.trim().split(/\s+/)[0] || "Student";
}

function getLocalTodayIso() {
  const now = new Date();
  const y = now.getFullYear();
  const mo = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${mo}-${d}`;
}

function computeLocalDaysRemaining(isoDate, fallbackDays) {
  if (!isoDate || typeof isoDate !== "string") return fallbackDays;
  const parts = isoDate.split("-").map(Number);
  if (parts.length !== 3 || parts.some((n) => Number.isNaN(n))) return fallbackDays;
  const now = new Date();
  const todayLocal = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const examLocal = new Date(parts[0], parts[1] - 1, parts[2]);
  return Math.max(0, Math.round((examLocal - todayLocal) / 86400000));
}

function QuizTrendChart({ trends }) {
  if (!trends || trends.length < 2) return null;
  const W = 420;
  const H = 110;
  const PAD = 16;
  const stepX = (W - PAD * 2) / Math.max(1, trends.length - 1);
  const points = trends.map((q, i) => {
    const val = Math.max(0, Math.min(100, Number(q.score_percent) || 0));
    const x = PAD + i * stepX;
    const y = H - PAD - (val / 100) * (H - PAD * 2);
    return { x, y, val, topic: q.topic_name };
  });
  const polyline = points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const area = `${points[0].x.toFixed(1)},${H - PAD} ${polyline} ${points[points.length - 1].x.toFixed(1)},${H - PAD}`;

  return (
    <div className="mb-3 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="h-[104px] w-full overflow-visible"
        role="img"
        aria-label={`Quiz accuracy trend across ${trends.length} attempts: ${trends.map((t) => `${t.topic_name} ${t.score_percent}%`).join(", ")}`}
      >
        {[0, 50, 100].map((tick) => {
          const y = H - PAD - (tick / 100) * (H - PAD * 2);
          return (
            <line
              key={tick}
              x1={PAD}
              x2={W - PAD}
              y1={y}
              y2={y}
              stroke="var(--border)"
              strokeDasharray="3 4"
              strokeWidth="1"
            />
          );
        })}
        <polygon points={area} fill="var(--accent-soft)" opacity="0.75" />
        <polyline
          points={polyline}
          fill="none"
          stroke="var(--accent)"
          strokeWidth="2.5"
          strokeLinejoin="round"
          strokeLinecap="round"
        />
        {points.map((p, idx) => (
          <circle
            key={idx}
            cx={p.x}
            cy={p.y}
            r="4"
            fill="var(--surface-elevated)"
            stroke="var(--accent)"
            strokeWidth="2.2"
          >
            <title>{`${p.topic}: ${p.val}%`}</title>
          </circle>
        ))}
      </svg>
    </div>
  );
}

function CoverageRing({ value = 0 }) {
  const pct = Math.max(0, Math.min(100, Number(value) || 0));
  const r = 16;
  const c = 2 * Math.PI * r;
  const offset = c - (pct / 100) * c;
  return (
    <svg width="40" height="40" viewBox="0 0 40 40" aria-hidden="true" className="-rotate-90">
      <circle cx="20" cy="20" r={r} fill="none" stroke="var(--border)" strokeWidth="4" />
      <circle
        cx="20"
        cy="20"
        r={r}
        fill="none"
        stroke="var(--accent)"
        strokeWidth="4"
        strokeLinecap="round"
        strokeDasharray={c}
        strokeDashoffset={offset}
        style={{ transition: "stroke-dashoffset 600ms cubic-bezier(0.22, 1, 0.36, 1)" }}
      />
    </svg>
  );
}

function MiniStationeryIcon() {
  return (
    <div className="relative hidden sm:block h-24 w-36 shrink-0 select-none" aria-hidden="true">
      <div
        className="absolute right-2 top-3 h-[76px] w-[112px] rounded-xl border border-white/25 bg-white/15"
        style={{ transform: "rotate(-6deg)" }}
      />
      <div
        className="relative ml-auto mt-1 h-[76px] w-[112px] rounded-xl bg-[#fcfdff] p-2.5 text-[#101114] shadow-xl"
        style={{ transform: "rotate(3deg)" }}
      >
        <div
          className="absolute -top-2 right-4 h-2.5 w-8 rounded-t bg-[#FF6838]"
        />
        <p className="font-display text-[10px] font-bold text-[#073DF3]">Study Card</p>
        <div className="mt-2 space-y-1.5">
          <div className="h-1.5 w-4/5 rounded-full bg-[#dce3f0]" />
          <div className="h-1.5 w-3/5 rounded-full bg-[#dce3f0]" />
          <div className="h-1.5 w-2/3 rounded-full bg-[#073DF3]/35" />
        </div>
      </div>
    </div>
  );
}

export function AnalyticsOverview({ user, data, isLoading, error, onRefresh }) {
  const navigate = useNavigate();
  const [todayTasks, setTodayTasks] = useState([]);
  const [updatingTaskId, setUpdatingTaskId] = useState(null);

  const totalPlanTasks = data?.plan_completion?.total_tasks ?? 0;

  const loadTodayTasks = useCallback(async () => {
    if (totalPlanTasks <= 0) {
      setTodayTasks([]);
      return;
    }
    try {
      const res = await listPlans();
      const todayIso = getLocalTodayIso();
      const allTasks = (res.plans || []).flatMap((p) =>
        (p.tasks || []).map((t) => ({ ...t, plan_title: p.title }))
      );
      const dueToday = allTasks.filter((t) => t.scheduled_date === todayIso);
      const picked =
        dueToday.length > 0
          ? dueToday
          : allTasks
              .filter((t) => t.status === "pending" && t.scheduled_date)
              .slice(0, 5);
      setTodayTasks(picked.slice(0, 6));
    } catch {
      // Non-blocking: overview metrics still render
    }
  }, [totalPlanTasks]);

  useEffect(() => {
    loadTodayTasks();
  }, [loadTodayTasks]);

  const handleToggleTask = async (task) => {
    const nextStatus = task.status === "completed" ? "pending" : "completed";
    setUpdatingTaskId(task.id);
    try {
      await updatePlanTaskStatus(task.id, nextStatus);
      setTodayTasks((prev) =>
        prev.map((t) => (t.id === task.id ? { ...t, status: nextStatus } : t))
      );
      if (typeof onRefresh === "function") onRefresh();
    } catch {
      // Ignore transient error; user can retry
    } finally {
      setUpdatingTaskId(null);
    }
  };

  if (isLoading) {
    return (
      <div className="space-y-6" aria-busy="true" aria-label="Loading academic analytics">
        <Skeleton className="h-[144px] w-full rounded-2xl" />
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[0, 1, 2, 3].map((idx) => (
            <Skeleton key={idx} className="h-[116px] w-full rounded-2xl" />
          ))}
        </div>
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Skeleton className="h-[260px] w-full rounded-2xl" />
          <Skeleton className="h-[260px] w-full rounded-2xl" />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div role="alert" className="rounded-2xl border border-rose-500/40 bg-rose-500/10 p-6 text-center text-sm font-medium text-rose-800 dark:text-rose-200">
        <p>{error}</p>
        <BlueprintButton variant="danger" size="sm" onClick={onRefresh} className="mt-3">
          Retry
        </BlueprintButton>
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
    mistake_summary,
    adaptive_summary,
    exam_priority_summary,
    mock_exam_summary,
    upcoming_exams,
    recommended_next_task,
    recent_activity,
  } = data;

  const firstName = getFirstName(user?.name);
  const greeting = getGreetingPrefix();
  const isEmptyAccount = totals.subjects === 0;

  // Derive real average quiz accuracy from trends when present
  const avgQuizAccuracy =
    quiz_trends && quiz_trends.length > 0
      ? Math.round(
          (quiz_trends.reduce((sum, item) => sum + Number(item.score_percent || 0), 0) /
            quiz_trends.length) *
            10
        ) / 10
      : null;

  return (
    <div className="space-y-6">
      {/* Personalized Greeting Header */}
      <div className="flex flex-col gap-1">
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-accent-text">
          Academic Blueprint
        </p>
        <h2 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-text-primary">
          {greeting}, {firstName}.
        </h2>
        <p className="text-sm text-text-muted">
          {isEmptyAccount
            ? "Let's build your semester study plan in four quick steps."
            : `Tracking ${totals.subjects} subject(s), ${totals.documents} study material(s), and ${totals.quizzes_completed} completed quiz(zes).`}
        </p>
      </div>

      {/* A. UP NEXT — Primary Cobalt Drafting-Grid Feature Panel */}
      <BlueprintPanel cobalt className="p-6 sm:p-7">
        <div
          aria-hidden="true"
          className="bp-draft-grid pointer-events-none absolute inset-0 opacity-60"
        />
        <div className="relative z-10 flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="max-w-xl">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/30 bg-white/15 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-[0.16em] text-white">
              <Sparkles className="h-3 w-3" aria-hidden="true" />
              Up Next
            </span>

            {recommended_next_task ? (
              <>
                <h3 className="mt-3 font-display text-xl sm:text-2xl font-bold tracking-tight text-white">
                  {recommended_next_task.title}
                </h3>
                <p className="mt-1.5 text-sm text-white/85">
                  Recommended from your current academic workspace progress.
                </p>
                <div className="mt-4">
                  <button
                    type="button"
                    onClick={() => navigate(recommended_next_task.route)}
                    className="inline-flex items-center gap-1.5 rounded-full bg-white px-5 py-2.5 text-sm font-semibold text-[#073DF3] shadow-lg transition hover:bg-[#eef2ff] cursor-pointer"
                  >
                    <span>Open Recommended Action</span>
                    <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                  </button>
                </div>
              </>
            ) : (() => {
              const fallback = isEmptyAccount
                ? {
                    title: "Start by adding your first subject",
                    desc: "Upload a syllabus and lecture notes so AI Study Pal can map gaps, cluster PYQs, and generate targeted practice.",
                    cta: "Create Subject",
                    route: "/dashboard/subjects",
                  }
                : totals.documents === 0
                ? {
                    title: "Upload your syllabus and notes",
                    desc: "Add PDF lecture notes, syllabus, or past papers to unlock gap analysis and page-cited practice.",
                    cta: "Upload Materials",
                    route: "/dashboard/materials",
                  }
                : totals.quizzes_completed === 0
                ? {
                    title: "Analyze your syllabus & start practice",
                    desc: "Map missing topics from your uploaded PDFs or test your recall with an adaptive quiz.",
                    cta: "Open Syllabus Analyzer",
                    route: "/dashboard/syllabus",
                  }
                : {
                    title: "Keep your momentum going",
                    desc: "Review due flashcards, practice weak concepts, or ask your AI Mentor what to focus on next.",
                    cta: "Go to Practice & Quizzes",
                    route: "/dashboard/quizzes",
                  };

              return (
                <>
                  <h3 className="mt-3 font-display text-xl sm:text-2xl font-bold tracking-tight text-white">
                    {fallback.title}
                  </h3>
                  <p className="mt-1.5 text-sm text-white/85">{fallback.desc}</p>
                  <div className="mt-4">
                    <button
                      type="button"
                      onClick={() => navigate(fallback.route)}
                      className="inline-flex items-center gap-1.5 rounded-full bg-white px-5 py-2.5 text-sm font-semibold text-[#073DF3] shadow-lg transition hover:bg-[#eef2ff] cursor-pointer"
                    >
                      <span>{fallback.cta}</span>
                      <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                </>
              );
            })()}
          </div>

          <MiniStationeryIcon />
        </div>
      </BlueprintPanel>

      {/* Actionable Empty Dashboard Onboarding (only when account has 0 subjects) */}
      {isEmptyAccount && (
        <BlueprintPanel className="p-6">
          <h3 className="font-display text-base font-bold text-text-primary">
            Getting Started Checklist
          </h3>
          <p className="mt-1 text-xs text-text-muted">
            Follow these four steps to unlock personalized analytics and exam planning.
          </p>
          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { step: "01", title: "Create a subject", desc: "Add your course name & code", route: "/dashboard/subjects", icon: BookOpenCheck },
              { step: "02", title: "Upload study materials", desc: "Syllabus, notes & PYQ PDFs", route: "/dashboard/materials", icon: FileUp },
              { step: "03", title: "Analyze syllabus", desc: "Find missing & partial topics", route: "/dashboard/syllabus", icon: Target },
              { step: "04", title: "Start practice", desc: "Quizzes, Viva & flashcards", route: "/dashboard/quizzes", icon: CheckCircle2 },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.step}
                  type="button"
                  onClick={() => navigate(item.route)}
                  className="group flex flex-col items-start rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 text-left transition hover:border-accent hover:bg-accent-soft/40 cursor-pointer"
                >
                  <div className="flex w-full items-center justify-between">
                    <span className="font-mono text-[11px] font-bold text-accent-text">
                      STEP {item.step}
                    </span>
                    <Icon className="h-4 w-4 text-text-muted group-hover:text-accent-text transition" aria-hidden="true" />
                  </div>
                  <p className="mt-3 text-sm font-semibold text-text-primary">{item.title}</p>
                  <p className="mt-0.5 text-xs text-text-muted">{item.desc}</p>
                </button>
              );
            })}
          </div>
        </BlueprintPanel>
      )}

      {/* B. Key Performance Metrics Row */}
      <m.div
        variants={staggerContainer}
        initial="hidden"
        animate="visible"
        className="grid grid-cols-2 items-stretch gap-4 lg:grid-cols-4"
      >
        <m.div variants={listItem} className="h-full">
          <BlueprintStat
            label="Weighted Syllabus Coverage"
            value={
              syllabus_coverage_avg !== null ? (
                <AnimatedNumber value={syllabus_coverage_avg} suffix="%" decimals={1} />
              ) : (
                "—"
              )
            }
            sublabel={`${totals.subjects} subject(s) tracked`}
            tone="primary"
            visual={<CoverageRing value={syllabus_coverage_avg ?? 0} />}
          />
        </m.div>
        <m.div variants={listItem} className="h-full">
          <BlueprintStat
            label="Quiz Accuracy"
            value={
              avgQuizAccuracy !== null ? (
                <AnimatedNumber value={avgQuizAccuracy} suffix="%" decimals={1} />
              ) : (
                "—"
              )
            }
            sublabel={`${totals.quizzes_completed} completed quiz(zes)`}
            tone="success"
          />
        </m.div>
        <m.div variants={listItem} className="h-full">
          <BlueprintStat
            label="Revision Cards Due"
            value={<AnimatedNumber value={revision_summary.due_today} />}
            sublabel={
              revision_summary.due_today > 0 ? (
                <button
                  type="button"
                  onClick={() => navigate("/dashboard/revision")}
                  className="font-semibold text-[#c2410c] dark:text-[#ff895e] hover:underline cursor-pointer"
                >
                  Start Revision &rarr;
                </button>
              ) : (
                `${revision_summary.total_cards} total cards`
              )
            }
            tone="orange"
          />
        </m.div>
        <m.div variants={listItem} className="h-full">
          <BlueprintStat
            label="Study Plan Progress"
            value={
              plan_completion.percent !== null ? (
                <AnimatedNumber value={plan_completion.percent} suffix="%" />
              ) : (
                "—"
              )
            }
            sublabel="Completion across all your study plans"
            visual={
              <div className="w-12 pt-1.5">
                <BlueprintProgress value={plan_completion.percent ?? 0} tone="success" className="h-1.5 w-full" label="Overall study plan completion" />
              </div>
            }
          />
        </m.div>
      </m.div>

      {/* C & D. Subject-wise Progress & Quiz Accuracy Trends */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <BlueprintPanel className="p-6 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="font-display text-base font-bold text-text-primary">
                Subject-wise Progress
              </h3>
              <p className="text-xs text-text-muted">Syllabus coverage and quiz accuracy per course</p>
            </div>
            <button
              type="button"
              onClick={() => navigate("/dashboard/subjects")}
              className="text-xs font-semibold text-accent-text hover:underline cursor-pointer shrink-0"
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
                  className="w-full rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-4 text-left hover:border-accent transition cursor-pointer space-y-2.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-sm font-semibold text-text-primary">
                      {s.name}
                    </span>
                    <span className="shrink-0 font-mono text-[11px] text-text-muted">
                      {s.document_count} docs
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div>
                      <div className="flex justify-between text-text-muted mb-1">
                        <span>Syllabus</span>
                        <span className="text-accent-text font-semibold tabular-nums">
                          {s.syllabus_coverage !== null ? `${s.syllabus_coverage}%` : "Not analyzed"}
                        </span>
                      </div>
                      <BlueprintProgress value={s.syllabus_coverage ?? 0} tone="primary" className="h-1.5 w-full" label={`${s.name} syllabus coverage`} />
                    </div>
                    <div>
                      <div className="flex justify-between text-text-muted mb-1">
                        <span>Quiz Acc.</span>
                        <span className="text-emerald-700 dark:text-emerald-300 font-semibold tabular-nums">
                          {s.quiz_accuracy !== null ? `${s.quiz_accuracy}%` : "No quizzes"}
                        </span>
                      </div>
                      <BlueprintProgress value={s.quiz_accuracy ?? 0} tone="success" className="h-1.5 w-full" label={`${s.name} quiz accuracy`} />
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </BlueprintPanel>

        <BlueprintPanel className="p-6 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="font-display text-base font-bold text-text-primary">
                Quiz Accuracy Trends
              </h3>
              <p className="text-xs text-text-muted">Performance across recent submitted quizzes</p>
            </div>
            <button
              type="button"
              onClick={() => navigate("/dashboard/quizzes")}
              className="text-xs font-semibold text-accent-text hover:underline cursor-pointer shrink-0"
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
            <div>
              <QuizTrendChart trends={quiz_trends} />
              <div className="space-y-3" role="list" aria-label="Recent quiz accuracy scores">
                {quiz_trends.map((q) => (
                  <div key={q.id} role="listitem" className="space-y-1.5">
                    <div className="flex justify-between text-xs gap-2">
                      <span className="text-text-primary font-medium truncate">
                        {q.subject_name ? `${q.subject_name}: ` : ""}{q.topic_name}
                      </span>
                      <span className="text-accent-text font-semibold tabular-nums shrink-0">
                        {q.score_percent}%
                      </span>
                    </div>
                    <BlueprintProgress
                      value={q.score_percent}
                      tone={q.score_percent >= 80 ? "success" : q.score_percent < 60 ? "danger" : "primary"}
                      className="h-2 w-full"
                      label={`${q.topic_name} quiz score`}
                    />
                  </div>
                ))}
              </div>
            </div>
          )}
        </BlueprintPanel>
      </div>

      {/* Today's Study Plan Paper Checklist (when a plan exists) */}
      {todayTasks.length > 0 && (
        <BlueprintPanel className="p-6">
          <div className="flex items-center justify-between gap-2 mb-4">
            <div>
              <h3 className="font-display text-base font-bold text-text-primary">
                Today&apos;s Study Plan
              </h3>
              <p className="text-xs text-text-muted">
                Check off scheduled tasks right from your dashboard
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigate("/dashboard/planner")}
              className="text-xs font-semibold text-accent-text hover:underline cursor-pointer shrink-0"
            >
              Open Full Planner
            </button>
          </div>
          <ul className="divide-y divide-border-token rounded-xl border border-border-token bg-[var(--glass-bg-subtle)]">
            {todayTasks.map((task) => {
              const done = task.status === "completed";
              return (
                <li
                  key={task.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-xs"
                >
                  <label className="flex items-center gap-3 min-w-0 flex-1 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={done}
                      disabled={updatingTaskId === task.id}
                      onChange={() => handleToggleTask(task)}
                      className="h-4 w-4 rounded border-border-strong accent-[#073DF3] cursor-pointer"
                    />
                    <span className={`truncate font-medium ${done ? "line-through text-text-muted" : "text-text-primary"}`}>
                      {task.topic_name}
                    </span>
                  </label>
                  <div className="flex items-center gap-2 shrink-0">
                    {task.priority_label && (
                      <span className="rounded-full border border-border-token px-2 py-0.5 text-[10px] font-semibold uppercase text-text-muted">
                        {task.priority_label}
                      </span>
                    )}
                    <span className="font-mono text-[11px] text-text-muted tabular-nums">
                      {task.duration_hours}h
                    </span>
                  </div>
                </li>
              );
            })}
          </ul>
        </BlueprintPanel>
      )}

      {/* E & F. Weak Topics, Strong Mastery (MIN_QUESTIONS_FOR_STRONG = 3), Upcoming Exams */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <BlueprintPanel className="p-6 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-base font-bold text-text-primary">Weak Concepts</h3>
            <span className="rounded-full bg-rose-500/12 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-rose-700 dark:text-rose-300">
              &lt; 60%
            </span>
          </div>
          {weak_concepts.length === 0 ? (
            <p className="text-xs leading-relaxed text-text-muted">
              No weak concepts flagged yet (topics below 60% accuracy appear here).
            </p>
          ) : (
            <ul className="space-y-2">
              {weak_concepts.map((c) => (
                <li
                  key={`${c.subject_id}-${c.topic_name}`}
                  className="flex justify-between rounded-xl border border-rose-500/25 bg-rose-500/10 px-3 py-2 text-xs font-medium text-rose-800 dark:text-rose-200"
                >
                  <span className="truncate pr-2">{c.subject_name ? `${c.subject_name}: ` : ""}{c.topic_name}</span>
                  <span className="shrink-0 font-semibold tabular-nums">{c.accuracy_percent}%</span>
                </li>
              ))}
            </ul>
          )}
        </BlueprintPanel>

        <BlueprintPanel className="p-6 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-base font-bold text-text-primary">Strong Concepts</h3>
            <span className="rounded-full bg-emerald-500/12 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-300">
              80%+ · 3Q+
            </span>
          </div>
          {strong_concepts.length === 0 ? (
            <p className="text-xs leading-relaxed text-text-muted">
              Topics with 80%+ quiz accuracy across at least 3 questions will appear here.
            </p>
          ) : (
            <ul className="space-y-2">
              {strong_concepts.map((c) => (
                <li
                  key={`${c.subject_id}-${c.topic_name}`}
                  className="flex justify-between rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-3 py-2 text-xs font-medium text-emerald-800 dark:text-emerald-200"
                >
                  <span className="truncate pr-2">{c.subject_name ? `${c.subject_name}: ` : ""}{c.topic_name}</span>
                  <span className="shrink-0 font-semibold tabular-nums">{c.accuracy_percent}%</span>
                </li>
              ))}
            </ul>
          )}
        </BlueprintPanel>

        <BlueprintPanel className="p-6 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-base font-bold text-text-primary">Upcoming Exams</h3>
            <button
              type="button"
              onClick={() => navigate("/dashboard/planner")}
              className="text-xs font-semibold text-accent-text hover:underline cursor-pointer"
            >
              Planner
            </button>
          </div>
          {upcoming_exams.length === 0 ? (
            <p className="text-xs leading-relaxed text-text-muted">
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
                  <span className="shrink-0 rounded-full bg-[#FF6838]/12 px-2 py-0.5 text-[11px] font-semibold text-[#c2410c] dark:text-[#ff895e] tabular-nums">
                    {computeLocalDaysRemaining(ex.exam_date, ex.days_remaining)}d left
                  </span>
                </li>
              ))}
            </ul>
          )}
        </BlueprintPanel>
      </div>

      {/* Compact Exam Priorities Overview (Phase 8D) */}
      {exam_priority_summary && exam_priority_summary.total_topics > 0 && (
        <BlueprintPanel className="p-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-accent-text">
              Your Exam Priorities
            </p>
            <p className="text-sm font-semibold text-text-primary">
              {exam_priority_summary.days_remaining !== null
                ? `Exam in ${exam_priority_summary.days_remaining} day${exam_priority_summary.days_remaining === 1 ? "" : "s"} · `
                : ""}
              {exam_priority_summary.critical_count} critical topic{exam_priority_summary.critical_count === 1 ? "" : "s"} &middot; ~{exam_priority_summary.estimated_total_hours}h est.
            </p>
            {exam_priority_summary.top_topic && (
              <p className="text-xs text-text-muted">
                Top focus: <span className="font-medium text-text-primary">{exam_priority_summary.top_topic}</span>
              </p>
            )}
          </div>
          <BlueprintButton
            variant="secondary"
            size="sm"
            onClick={() => navigate("/dashboard/exam-priorities")}
          >
            View priorities →
          </BlueprintButton>
        </BlueprintPanel>
      )}

      {/* Compact Mock Exams Overview (Phase 8E) */}
      {mock_exam_summary && (
        <BlueprintPanel className="p-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-accent-text">
              Mock Exams
            </p>
            <p className="text-sm font-semibold text-text-primary">
              {mock_exam_summary.has_active_attempt
                ? "Active timed mock exam ready to resume"
                : mock_exam_summary.completed_count > 0
                ? `${mock_exam_summary.completed_count} completed · Latest ${mock_exam_summary.latest_marks_percent ?? 0}%`
                : "Simulate a timed paper grounded in your notes"}
            </p>
          </div>
          <BlueprintButton
            variant="secondary"
            size="sm"
            onClick={() => navigate("/dashboard/mock-exams")}
          >
            {mock_exam_summary.has_active_attempt ? "Resume exam →" : "Open mock exams →"}
          </BlueprintButton>
        </BlueprintPanel>
      )}

      {/* Compact Exam Readiness Summary (Phase 8F.3) */}
      <ReadinessSummaryCard subjectProgress={subject_progress} />

      {/* Compact Personalized Practice Overview (Phase 8C) */}
      {adaptive_summary &&
        (adaptive_summary.has_active_session ||
          (adaptive_summary.has_available_questions &&
            (adaptive_summary.recommended_topics || []).length > 0)) && (
          <BlueprintPanel className="p-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-accent-text">
                Your Personalized Practice
              </p>
              {adaptive_summary.has_active_session ? (
                <p className="text-sm font-semibold text-text-primary">
                  Unfinished session ({adaptive_summary.active_session.answered_count}/
                  {adaptive_summary.active_session.actual_count} answered)
                </p>
              ) : (
                <>
                  <p className="text-sm font-semibold text-text-primary">
                    {adaptive_summary.recommended_topics[0].canonical_topic}
                    <span className="font-normal text-text-muted">
                      {" "}
                      &middot; {adaptive_summary.recommended_topics[0].subject_name}
                    </span>
                  </p>
                  <p className="text-xs text-text-muted">
                    {adaptive_summary.recommended_topics[0].primary_reason}
                  </p>
                </>
              )}
            </div>
            <BlueprintButton
              variant="primary"
              size="sm"
              onClick={() => navigate("/dashboard/adaptive")}
            >
              {adaptive_summary.has_active_session ? "Resume Practice" : "Start Practice"}
            </BlueprintButton>
          </BlueprintPanel>
        )}

      {/* Compact Mistake Notebook Overview (Phase 8B) */}
      {mistake_summary && mistake_summary.total_unique_mistakes > 0 && (
        <BlueprintPanel className="p-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-accent-text">
              Mistake Notebook
            </p>
            <p className="text-sm font-semibold text-text-primary">
              {mistake_summary.unresolved_count} unresolved &middot; {mistake_summary.repeated_count} repeated &middot; {mistake_summary.improving_count} improving
            </p>
            {mistake_summary.top_missed_topic && (
              <p className="text-xs text-text-muted">
                Most missed: <span className="font-medium text-text-primary">{mistake_summary.top_missed_topic.canonical_topic}</span> ({mistake_summary.top_missed_topic.total_occurrences} occurrences)
              </p>
            )}
          </div>
          <BlueprintButton
            variant="secondary"
            size="sm"
            onClick={() => navigate("/dashboard/mistakes")}
          >
            Open Mistake Notebook
          </BlueprintButton>
        </BlueprintPanel>
      )}

      {/* Recent Academic Activity */}
      <BlueprintPanel className="p-6">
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
          <ul className="divide-y divide-border-token rounded-xl border border-border-token bg-[var(--glass-bg-subtle)]">
            {recent_activity.map((act, idx) => (
              <li
                key={idx}
                className="flex items-center justify-between gap-3 px-4 py-3 text-xs"
              >
                <button
                  type="button"
                  onClick={() => navigate(act.route)}
                  className="text-left font-medium text-text-primary hover:text-accent-text cursor-pointer truncate"
                >
                  {act.label}
                </button>
                <span className="shrink-0 font-mono text-[11px] text-text-muted">
                  {new Date(act.timestamp).toLocaleDateString()}
                </span>
              </li>
            ))}
          </ul>
        )}
      </BlueprintPanel>
    </div>
  );
}
