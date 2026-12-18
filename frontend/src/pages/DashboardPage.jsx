import { useCallback, useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { listSubjects } from "../api/subjects";
import { ComingSoonPanel } from "../components/dashboard/ComingSoonPanel";
import { DashboardHeader } from "../components/dashboard/DashboardHeader";
import { EmptyStateCard } from "../components/dashboard/EmptyStateCard";
import { NavIcon } from "../components/dashboard/NavIcon";
import { Sidebar } from "../components/dashboard/Sidebar";
import { MaterialsSection } from "../components/materials/MaterialsSection";
import { PlannerSection } from "../components/planner/PlannerSection";
import { PyqAnalyzerSection } from "../components/pyq/PyqAnalyzerSection";
import { QuizzesSection } from "../components/quizzes/QuizzesSection";
import { RevisionSection } from "../components/revision/RevisionSection";
import { SubjectsSection } from "../components/subjects/SubjectsSection";
import { SyllabusAnalyzerSection } from "../components/syllabus/SyllabusAnalyzerSection";
import { VivaSection } from "../components/viva/VivaSection";
import { DASHBOARD_NAV_ITEMS } from "../config/navigation";
import { useAuth } from "../context/AuthContext";

export function DashboardPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { subjectId } = useParams();

  const isSubjectsRoute = location.pathname.startsWith("/dashboard/subjects");
  const isMaterialsRoute = location.pathname.startsWith("/dashboard/materials");
  const isSyllabusRoute = location.pathname.startsWith("/dashboard/syllabus");
  const isPyqRoute = location.pathname.startsWith("/dashboard/pyq");
  const isQuizzesRoute = location.pathname.startsWith("/dashboard/quizzes");
  const isPlannerRoute = location.pathname.startsWith("/dashboard/planner");
  const isVivaRoute = location.pathname.startsWith("/dashboard/viva");
  const isRevisionRoute = location.pathname.startsWith("/dashboard/revision");

  const [activeNavId, setActiveNavId] = useState(
    isSubjectsRoute
      ? "subjects"
      : isMaterialsRoute
      ? "materials"
      : isSyllabusRoute
      ? "syllabus"
      : isPyqRoute
      ? "pyq"
      : isQuizzesRoute
      ? "quizzes"
      : isPlannerRoute
      ? "planner"
      : isVivaRoute
      ? "viva"
      : isRevisionRoute
      ? "revision"
      : "overview"
  );
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const [overviewSubjects, setOverviewSubjects] = useState([]);
  const [overviewTotal, setOverviewTotal] = useState(0);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [overviewError, setOverviewError] = useState("");

  useEffect(() => {
    if (location.pathname.startsWith("/dashboard/subjects")) {
      setActiveNavId("subjects");
    } else if (location.pathname.startsWith("/dashboard/materials")) {
      setActiveNavId("materials");
    } else if (location.pathname.startsWith("/dashboard/syllabus")) {
      setActiveNavId("syllabus");
    } else if (location.pathname.startsWith("/dashboard/pyq")) {
      setActiveNavId("pyq");
    } else if (location.pathname.startsWith("/dashboard/quizzes")) {
      setActiveNavId("quizzes");
    } else if (location.pathname.startsWith("/dashboard/planner")) {
      setActiveNavId("planner");
    } else if (location.pathname.startsWith("/dashboard/viva")) {
      setActiveNavId("viva");
    } else if (location.pathname.startsWith("/dashboard/revision")) {
      setActiveNavId("revision");
    } else if (location.pathname === "/dashboard") {
      setActiveNavId((prev) =>
        ["subjects", "materials", "syllabus", "pyq", "quizzes", "planner", "viva", "revision"].includes(prev)
          ? "overview"
          : prev
      );
    }
  }, [location.pathname]);

  const fetchOverviewSubjects = useCallback(async () => {
    setOverviewLoading(true);
    setOverviewError("");
    try {
      const data = await listSubjects();
      setOverviewSubjects(data.subjects || []);
      setOverviewTotal(data.total ?? 0);
    } catch (err) {
      setOverviewError(
        err instanceof Error ? err.message : "Failed to load subjects."
      );
    } finally {
      setOverviewLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOverviewSubjects();
  }, [fetchOverviewSubjects]);

  const activeItem =
    DASHBOARD_NAV_ITEMS.find((item) => item.id === activeNavId) ||
    DASHBOARD_NAV_ITEMS[0];

  const upcomingModules = DASHBOARD_NAV_ITEMS.filter(
    (item) => item.comingSoon && item.id !== "settings"
  );

  const handleSelectNav = (id) => {
    setActiveNavId(id);
    if (id === "subjects") {
      navigate("/dashboard/subjects");
    } else if (id === "materials") {
      navigate("/dashboard/materials");
    } else if (id === "syllabus") {
      navigate("/dashboard/syllabus");
    } else if (id === "pyq") {
      navigate("/dashboard/pyq");
    } else if (id === "quizzes") {
      navigate("/dashboard/quizzes");
    } else if (id === "planner") {
      navigate("/dashboard/planner");
    } else if (id === "viva") {
      navigate("/dashboard/viva");
    } else if (id === "revision") {
      navigate("/dashboard/revision");
    } else {
      navigate("/dashboard");
    }
  };

  const handleLogout = async () => {
    setIsLoggingOut(true);
    try {
      await logout();
      navigate("/login", { replace: true });
    } finally {
      setIsLoggingOut(false);
    }
  };

  const recentSubjects = overviewSubjects.slice(0, 4);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex">
      <Sidebar
        activeId={activeNavId}
        onSelect={handleSelectNav}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((prev) => !prev)}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <div className="flex flex-1 flex-col min-w-0">
        <DashboardHeader
          title={activeItem.label}
          user={user}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
          onLogout={handleLogout}
          isLoggingOut={isLoggingOut}
        />

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-6xl space-y-6">
            {activeItem.id === "subjects" ? (
              <SubjectsSection
                selectedSubjectId={subjectId || null}
                onClearSelectedSubject={() => {
                  if (subjectId) {
                    navigate("/dashboard/subjects", { replace: true });
                  }
                }}
                onSubjectsChanged={fetchOverviewSubjects}
              />
            ) : activeItem.id === "materials" ? (
              <MaterialsSection />
            ) : activeItem.id === "syllabus" ? (
              <SyllabusAnalyzerSection />
            ) : activeItem.id === "pyq" ? (
              <PyqAnalyzerSection />
            ) : activeItem.id === "quizzes" ? (
              <QuizzesSection />
            ) : activeItem.id === "planner" ? (
              <PlannerSection />
            ) : activeItem.id === "viva" ? (
              <VivaSection />
            ) : activeItem.id === "revision" ? (
              <RevisionSection />
            ) : activeItem.comingSoon ? (
              <ComingSoonPanel
                item={activeItem}
                onReturnToOverview={() => handleSelectNav("overview")}
              />
            ) : (
              <>
                {/* Welcome Banner */}
                <section className="rounded-2xl border border-slate-800 bg-gradient-to-r from-slate-900 via-slate-900 to-indigo-950/40 p-6 sm:p-7 shadow-xl">
                  <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-widest text-indigo-400">
                        Student Dashboard
                      </p>
                      <h2 className="mt-1.5 text-xl sm:text-2xl font-semibold text-white">
                        Welcome, {user?.name}
                      </h2>
                      <p className="mt-1.5 text-sm text-slate-400">
                        {user?.email} &middot;{" "}
                        {overviewTotal > 0
                          ? `You have ${overviewTotal} registered ${
                              overviewTotal === 1 ? "subject" : "subjects"
                            }.`
                          : "Add your courses in My Subjects to get started."}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-3">
                      <button
                        type="button"
                        onClick={() => handleSelectNav("subjects")}
                        className="rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-500 transition cursor-pointer"
                      >
                        Go to My Subjects
                      </button>
                      <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
                        Session Active
                      </span>
                    </div>
                  </div>
                </section>

                {/* Primary Overview Sections */}
                <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                  {/* Academic Progress */}
                  <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 shadow-lg">
                    <div className="mb-4 flex items-center justify-between gap-2">
                      <h3 className="text-base font-semibold text-white">
                        Academic Progress
                      </h3>
                      <span className="rounded-md border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-xs font-medium text-indigo-300">
                        {overviewLoading
                          ? "Loading..."
                          : `${overviewTotal} ${
                              overviewTotal === 1 ? "subject" : "subjects"
                            }`}
                      </span>
                    </div>

                    <div className="mb-4 rounded-xl border border-slate-800 bg-slate-950/70 p-4 flex items-center justify-between">
                      <div>
                        <p className="text-xs text-slate-400">
                          Total Registered Subjects
                        </p>
                        <p className="mt-1 text-2xl font-semibold text-white">
                          {overviewLoading ? "—" : overviewTotal}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleSelectNav("subjects")}
                        className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-indigo-500/50 hover:text-white transition cursor-pointer"
                      >
                        Manage Subjects
                      </button>
                    </div>

                    <EmptyStateCard
                      title="Study metrics awaiting materials"
                      description="Syllabus coverage and quiz mastery will appear here once study materials and quizzes are added."
                      icon={<NavIcon id="syllabus" />}
                    />
                  </section>

                  {/* Subject Summaries */}
                  <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 shadow-lg">
                    <div className="mb-4 flex items-center justify-between gap-2">
                      <h3 className="text-base font-semibold text-white">
                        Subject Summaries
                      </h3>
                      <button
                        type="button"
                        onClick={() => handleSelectNav("subjects")}
                        className="text-xs font-medium text-indigo-400 hover:text-indigo-300 cursor-pointer"
                      >
                        View all
                      </button>
                    </div>

                    {overviewLoading ? (
                      <div className="flex items-center gap-2 py-8 text-sm text-slate-400">
                        <span className="h-4 w-4 animate-spin rounded-full border-2 border-indigo-400 border-t-transparent" />
                        <span>Loading subjects...</span>
                      </div>
                    ) : overviewError ? (
                      <div
                        role="alert"
                        className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-4 text-xs text-rose-300"
                      >
                        {overviewError}
                      </div>
                    ) : recentSubjects.length === 0 ? (
                      <EmptyStateCard
                        title="No subjects enrolled"
                        description="Add your university courses in My Subjects to see them summarized here."
                        icon={<NavIcon id="subjects" />}
                      />
                    ) : (
                      <ul className="space-y-2.5">
                        {recentSubjects.map((subj) => (
                          <li key={subj.id}>
                            <button
                              type="button"
                              onClick={() =>
                                navigate(`/dashboard/subjects/${subj.id}`)
                              }
                              className="w-full flex items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/70 px-4 py-3 text-left hover:border-indigo-500/40 hover:bg-slate-900 transition cursor-pointer"
                            >
                              <div className="min-w-0">
                                <p className="truncate text-sm font-medium text-slate-100">
                                  {subj.name}
                                </p>
                                <p className="mt-0.5 truncate text-xs text-slate-400">
                                  {[subj.subject_code, subj.semester]
                                    .filter(Boolean)
                                    .join(" · ") || "No code or semester"}
                                </p>
                              </div>
                              <span className="shrink-0 text-xs font-medium text-indigo-400">
                                View &rarr;
                              </span>
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}
                  </section>
                </div>

                {/* Recent Activity */}
                <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 shadow-lg">
                  <div className="mb-4 flex items-center justify-between gap-2">
                    <h3 className="text-base font-semibold text-white">
                      Recent Activity
                    </h3>
                    <span className="rounded-md border border-slate-700 bg-slate-800/80 px-2 py-0.5 text-xs text-slate-300">
                      {recentSubjects.length}{" "}
                      {recentSubjects.length === 1 ? "item" : "items"}
                    </span>
                  </div>

                  {recentSubjects.length === 0 ? (
                    <EmptyStateCard
                      title="No recent study activity"
                      description="Newly added subjects, uploaded materials, and syllabus analyses will appear here."
                      icon={<NavIcon id="materials" />}
                    />
                  ) : (
                    <ul className="divide-y divide-slate-800/80 rounded-xl border border-slate-800 bg-slate-950/60">
                      {recentSubjects.map((subj) => (
                        <li
                          key={subj.id}
                          className="flex flex-col gap-1 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
                        >
                          <div className="text-sm text-slate-200">
                            Added subject{" "}
                            <button
                              type="button"
                              onClick={() =>
                                navigate(`/dashboard/subjects/${subj.id}`)
                              }
                              className="font-medium text-indigo-400 hover:text-indigo-300 cursor-pointer"
                            >
                              {subj.name}
                            </button>
                          </div>
                          <span className="text-xs text-slate-500">
                            {new Date(subj.created_at).toLocaleDateString()}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>

                {/* Upcoming Modules */}
                <section className="rounded-2xl border border-slate-800 bg-slate-900/50 p-6">
                  <div className="mb-4">
                    <h3 className="text-base font-semibold text-white">
                      Upcoming Modules
                    </h3>
                    <p className="text-xs text-slate-400">
                      Select any module to preview its planned scope.
                    </p>
                  </div>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {upcomingModules.map((item) => (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => handleSelectNav(item.id)}
                        className="flex flex-col items-start rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-left hover:border-indigo-500/40 hover:bg-slate-900 transition cursor-pointer"
                      >
                        <div className="flex w-full items-center justify-between gap-2">
                          <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-800 bg-slate-900 text-indigo-400">
                            <NavIcon id={item.id} className="h-4 w-4" />
                          </span>
                          <span className="rounded border border-slate-700/80 bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-400">
                            Coming Soon
                          </span>
                        </div>
                        <span className="mt-3 text-sm font-medium text-slate-100">
                          {item.label}
                        </span>
                        <span className="mt-1 text-xs leading-relaxed text-slate-400">
                          {item.description}
                        </span>
                      </button>
                    ))}
                  </div>
                </section>
              </>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
