import { ChevronDown, ChevronRight } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { NewtonCradleLoader } from "../ui/NewtonCradleLoader";

function priorityBadgeInfo(task) {
  const label =
    task.priority_label ||
    (Number(task.priority_score) >= 5
      ? "High"
      : Number(task.priority_score) >= 3
      ? "Medium"
      : "Low");
  const styles =
    label === "High"
      ? "border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-500/15 text-rose-800 dark:text-rose-300"
      : label === "Medium"
      ? "border-amber-300 dark:border-amber-500/35 bg-amber-100 dark:bg-amber-500/15 text-amber-800 dark:text-amber-300"
      : "border-emerald-300 dark:border-emerald-500/30 bg-emerald-100 dark:bg-emerald-500/15 text-emerald-800 dark:text-emerald-300";
  return { label, styles };
}
import { Skeleton } from "../ui";
import { useAuth } from "../../context/AuthContext";
import {
  createPlan,
  deletePlan,
  listPlans,
  reschedulePlan,
  updatePlanTaskStatus,
} from "../../api/planner";
import { listSubjects } from "../../api/subjects";
import { useRouteContextParams } from "../../hooks/useRouteContextParams";
import { EmptyStateCard } from "../dashboard/EmptyStateCard";
import { NavIcon } from "../dashboard/NavIcon";

export function PlannerSection() {
  const { user } = useAuth();
  const [subjects, setSubjects] = useState([]);
  const [plans, setPlans] = useState([]);
  const [activePlan, setActivePlan] = useState(null);

  const [title, setTitle] = useState("");
  const [examDate, setExamDate] = useState("");
  const [dailyHours, setDailyHours] = useState(
    user?.preferences?.default_daily_hours ?? 3
  );
  const [targetMarks, setTargetMarks] = useState(85);
  const [selectedSubjectIds, setSelectedSubjectIds] = useState([]);
  const [completedInput, setCompletedInput] = useState("");
  const [survivalMode, setSurvivalMode] = useState(false);

  const { rawSubjectId } = useRouteContextParams({
    subjects,
    onApplySubject: (id) => setSelectedSubjectIds([Number(id)]),
  });

  const [isLoading, setIsLoading] = useState(true);
  const [isCreating, setIsCreating] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [showUnscheduled, setShowUnscheduled] = useState(false);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const [subjRes, planRes] = await Promise.all([
        listSubjects(),
        listPlans(),
      ]);
      const subjList = subjRes.subjects || [];
      const planList = planRes.plans || [];
      setSubjects(subjList);
      setPlans(planList);
      setSelectedSubjectIds((prev) => {
        if (prev.length > 0) return prev;
        if (rawSubjectId && subjList.some((s) => String(s.id) === rawSubjectId)) {
          return [Number(rawSubjectId)];
        }
        return subjList.map((s) => s.id);
      });
      if (planList.length > 0 && !activePlan) {
        setActivePlan(planList[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load study plans.");
    } finally {
      setIsLoading(false);
    }
  }, [activePlan, rawSubjectId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!examDate || selectedSubjectIds.length === 0) {
      setError("Select an exam date and at least one subject.");
      return;
    }
    setError("");
    setNotice("");
    setIsCreating(true);
    try {
      const completedTopics = completedInput
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      const res = await createPlan({
        title: title.trim() || undefined,
        exam_date: examDate,
        daily_hours: Number(dailyHours),
        target_marks: targetMarks ? Number(targetMarks) : null,
        subject_ids: selectedSubjectIds,
        completed_topics: completedTopics,
        survival_mode: survivalMode,
      });
      setActivePlan(res.plan);
      setPlans((prev) => [res.plan, ...prev]);
      setNotice("Adaptive study plan generated and saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate plan.");
    } finally {
      setIsCreating(false);
    }
  };

  const handleToggleTask = async (task) => {
    const nextStatus = task.status === "completed" ? "pending" : "completed";
    const res = await updatePlanTaskStatus(task.id, nextStatus);
    setActivePlan(res.plan);
    setPlans((prev) => prev.map((p) => (p.id === res.plan.id ? res.plan : p)));
  };

  const handleReschedule = async (planId) => {
    const res = await reschedulePlan(planId);
    setActivePlan(res.plan);
    setPlans((prev) => prev.map((p) => (p.id === res.plan.id ? res.plan : p)));
    setNotice("Pending tasks rescheduled from today.");
  };

  if (isLoading) {
    return (
      <div className="space-y-4" role="status" aria-busy="true" aria-label="Loading Study Planner">
        <span className="sr-only">Loading Study Planner...</span>
        <Skeleton className="h-48 w-full rounded-2xl" />
        <Skeleton className="h-64 w-full rounded-2xl" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl">
        <h2 className="text-xl font-semibold text-text-primary">
          Intelligent Study Planner
        </h2>
        <p className="mt-1 text-sm text-text-muted">
          Generate prerequisite-ordered daily schedules from syllabus gaps,
          quiz weaknesses, and historical PYQ importance.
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
              description="Add at least one subject in My Subjects before creating a study plan."
              icon={<NavIcon id="planner" />}
            />
          </div>
        ) : (
          <form onSubmit={handleGenerate} className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label htmlFor="planner-title" className="block text-xs font-medium text-text-primary mb-1.5">
                Plan Title
              </label>
              <input
                id="planner-title"
                type="text"
                placeholder="Plan title (optional)"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="glass-input w-full rounded-xl px-3.5 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="planner-exam-date" className="block text-xs font-medium text-text-primary mb-1.5">
                Exam Date
              </label>
              <input
                id="planner-exam-date"
                type="date"
                required
                aria-label="Exam date"
                value={examDate}
                onChange={(e) => setExamDate(e.target.value)}
                className="glass-input w-full rounded-xl px-3.5 py-2 text-sm [color-scheme:dark] [html[data-theme='light']_&]:[color-scheme:light]"
              />
            </div>
            <div>
              <label htmlFor="planner-daily-hours" className="block text-xs font-medium text-text-primary mb-1.5">
                Daily Hours
              </label>
              <input
                id="planner-daily-hours"
                type="number"
                step="0.5"
                min="0.5"
                max="16"
                aria-label="Daily study hours"
                value={dailyHours}
                onChange={(e) => setDailyHours(e.target.value)}
                placeholder="Daily hours"
                className="glass-input w-full rounded-xl px-3.5 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="planner-target-marks" className="block text-xs font-medium text-text-primary mb-1.5">
                Target Marks
              </label>
              <input
                id="planner-target-marks"
                type="number"
                min="1"
                max="100"
                aria-label="Target marks"
                value={targetMarks}
                onChange={(e) => setTargetMarks(e.target.value)}
                placeholder="Target marks"
                className="glass-input w-full rounded-xl px-3.5 py-2 text-sm"
              />
            </div>

            <div className="sm:col-span-2 lg:col-span-4 flex flex-wrap gap-2 items-center">
              <span className="text-xs text-text-muted mr-1">Subjects:</span>
              {subjects.map((s) => {
                const checked = selectedSubjectIds.includes(s.id);
                return (
                  <label
                    key={s.id}
                    className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs cursor-pointer ${
                      checked
                        ? "border-accent/35 bg-accent-soft text-accent-text"
                        : "border-border-token bg-[var(--glass-bg-subtle)] text-text-muted"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() =>
                        setSelectedSubjectIds((prev) =>
                          prev.includes(s.id)
                            ? prev.filter((i) => i !== s.id)
                            : [...prev, s.id]
                        )
                      }
                      className="accent-[#073DF3]"
                    />
                    <span>{s.name}</span>
                  </label>
                );
              })}
            </div>

            <input
              type="text"
              placeholder="Completed topics (optional)"
              aria-label="Completed topics"
              value={completedInput}
              onChange={(e) => setCompletedInput(e.target.value)}
              className="glass-input w-full min-w-0 sm:col-span-2 lg:col-span-3 rounded-xl px-3.5 py-2 text-sm"
            />

            <label className="inline-flex items-center gap-2 text-xs text-amber-800 dark:text-amber-300 cursor-pointer">
              <input
                type="checkbox"
                checked={survivalMode}
                onChange={(e) => setSurvivalMode(e.target.checked)}
                className="accent-amber-500"
              />
              <span>Exam Survival Mode</span>
            </label>

            <div className="sm:col-span-2 lg:col-span-4">
              <button
                type="submit"
                disabled={isCreating}
                className="rounded-lg bg-accent px-5 py-2.5 text-sm font-medium text-white hover:bg-accent-hover disabled:opacity-50 cursor-pointer"
              >
                {isCreating ? "Generating Schedule..." : "Generate Study Plan"}
              </button>
            </div>
          </form>
        )}
      </section>

      {isCreating && (
        <section className="rounded-2xl border border-border-token glass-surface p-8 shadow-xl">
          <NewtonCradleLoader
            label="Generating your study plan..."
            description="Ordering prerequisites, balancing daily capacity, and reserving revision time."
          />
        </section>
      )}

      {activePlan && (
        <section className="rounded-2xl border border-border-token glass-surface p-6 shadow-xl space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border-token pb-4">
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-lg font-semibold text-text-primary">
                  {activePlan.title}
                </h3>
                {activePlan.survival_mode && (
                  <span className="rounded-md border border-amber-300 dark:border-amber-500/35 bg-amber-100 dark:bg-amber-500/15 px-2 py-0.5 text-xs font-medium text-amber-800 dark:text-amber-300">
                    Survival Mode
                  </span>
                )}
              </div>
              <p className="text-xs text-text-muted">
                Exam: {activePlan.exam_date} &middot; {activePlan.daily_hours}h/day &middot;{" "}
                {activePlan.completed_tasks}/{activePlan.total_tasks} completed ({activePlan.progress_percent}%)
              </p>
            </div>

            <button
              type="button"
              onClick={() => handleReschedule(activePlan.id)}
              className="rounded-lg border border-accent/35 bg-accent-soft px-3.5 py-1.5 text-xs font-medium text-accent-text hover:bg-accent-hover/20 cursor-pointer"
            >
              Reschedule Missed Tasks
            </button>
          </div>

          {activePlan.unscheduled_topics?.length > 0 && (
            <p role="status" className="text-sm text-text-muted">
              {activePlan.unscheduled_topics.length} topics unscheduled. Remaining study time: {activePlan.required_additional_hours}h.
              Check available time and prerequisite conflicts.
            </p>
          )}
          <div className="space-y-4">
            {(() => {
              const scheduledMap = new Map();
              const unscheduled = [];
              for (const task of activePlan.tasks) {
                if (task.scheduled_date) {
                  if (!scheduledMap.has(task.scheduled_date)) {
                    scheduledMap.set(task.scheduled_date, []);
                  }
                  scheduledMap.get(task.scheduled_date).push(task);
                } else {
                  unscheduled.push(task);
                }
              }
              const renderTask = (task) => {
                const done = task.status === "completed";
                const badge = priorityBadgeInfo(task);
                return (
                  <div
                    key={task.id}
                    className="flex items-start justify-between gap-3 rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] p-3.5"
                  >
                    <label className="flex items-start gap-3 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={done}
                        onChange={() => handleToggleTask(task)}
                        className="mt-1 accent-[#073DF3]"
                      />
                      <div>
                        <p
                          className={`text-sm font-medium ${
                            done ? "line-through text-text-muted" : "text-text-primary"
                          }`}
                        >
                          {task.topic_name}
                        </p>
                        <p className="text-xs text-text-muted">
                          {task.subject_name} &middot; {task.duration_hours}h &middot; {task.priority_reason}
                        </p>
                      </div>
                    </label>
                    <span className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-medium ${badge.styles}`}>
                      {badge.label}
                    </span>
                  </div>
                );
              };

              return (
                <>
                  {Array.from(scheduledMap.entries()).map(([dateKey, dayTasks]) => {
                    const dayHours = dayTasks.reduce(
                      (sum, t) => sum + Number(t.duration_hours || 0),
                      0
                    );
                    return (
                      <div key={dateKey} className="space-y-2">
                        <div className="flex items-center justify-between text-xs font-semibold text-text-primary px-1">
                          <span>{dateKey}</span>
                          <span className="text-text-muted font-normal">
                            {dayHours.toFixed(1)}h / {activePlan.daily_hours}h
                          </span>
                        </div>
                        <div className="space-y-2">{dayTasks.map(renderTask)}</div>
                      </div>
                    );
                  })}

                  {unscheduled.length > 0 && (
                    <div className="rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] overflow-hidden">
                      <button
                        type="button"
                        onClick={() => setShowUnscheduled((v) => !v)}
                        aria-expanded={showUnscheduled}
                        className="flex w-full items-center justify-between px-4 py-2.5 text-xs font-medium text-text-muted hover:text-text-primary cursor-pointer"
                      >
                        <span>Unscheduled tasks ({unscheduled.length})</span>
                        {showUnscheduled ? (
                          <ChevronDown className="h-4 w-4" aria-hidden="true" />
                        ) : (
                          <ChevronRight className="h-4 w-4" aria-hidden="true" />
                        )}
                      </button>
                      {showUnscheduled && (
                        <div className="border-t border-border-token p-3 space-y-2">
                          {unscheduled.map(renderTask)}
                        </div>
                      )}
                    </div>
                  )}
                </>
              );
            })()}
          </div>
        </section>
      )}

      {plans.length > 0 && (
        <section className="rounded-2xl border border-border-token glass-surface p-6 space-y-2">
          <h3 className="text-base font-semibold text-text-primary">Saved Study Plans</h3>
          {plans.map((p) => (
            <div
              key={p.id}
              className="flex items-center justify-between rounded-xl border border-border-token bg-[var(--glass-bg-subtle)] px-4 py-2.5 text-xs"
            >
              <span className="text-text-primary font-medium">
                {p.title} ({p.progress_percent}%)
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setActivePlan(p)}
                  className="rounded border border-accent/35 bg-accent-soft px-2.5 py-1 text-accent-text cursor-pointer"
                >
                  Open
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    await deletePlan(p.id);
                    if (activePlan?.id === p.id) setActivePlan(null);
                    setPlans((prev) => prev.filter((x) => x.id !== p.id));
                  }}
                  className="rounded border border-rose-300 dark:border-rose-500/35 bg-rose-100 dark:bg-rose-100 dark:bg-rose-500/15 px-2.5 py-1 text-rose-800 dark:text-rose-300 cursor-pointer"
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
        </section>
      )}
    </div>
  );
}
