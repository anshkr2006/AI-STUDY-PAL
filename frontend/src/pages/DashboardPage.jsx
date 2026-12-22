import { AnimatePresence, m } from "framer-motion";
import { Suspense, lazy, useCallback, useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { getAnalyticsOverview } from "../api/analytics";
import { AnalyticsOverview } from "../components/dashboard/AnalyticsOverview";
import { ComingSoonPanel } from "../components/dashboard/ComingSoonPanel";
import { DashboardHeader } from "../components/dashboard/DashboardHeader";
import { Sidebar } from "../components/dashboard/Sidebar";
import { Skeleton } from "../components/ui";
import { DASHBOARD_NAV_ITEMS } from "../config/navigation";
import { useAuth } from "../context/AuthContext";
import { pageTransition } from "../lib/motion";

const MaterialsSection = lazy(() =>
  import("../components/materials/MaterialsSection").then((m) => ({
    default: m.MaterialsSection,
  }))
);
const MentorSection = lazy(() =>
  import("../components/mentor/MentorSection").then((m) => ({
    default: m.MentorSection,
  }))
);
const ExamPrioritiesSection = lazy(() =>
  import("../components/exam/ExamPrioritiesSection").then((m) => ({
    default: m.ExamPrioritiesSection,
  }))
);
const MockExamsSection = lazy(() =>
  import("../components/exam/MockExamsSection").then((m) => ({
    default: m.MockExamsSection,
  }))
);
const PlannerSection = lazy(() =>
  import("../components/planner/PlannerSection").then((m) => ({
    default: m.PlannerSection,
  }))
);
const PyqAnalyzerSection = lazy(() =>
  import("../components/pyq/PyqAnalyzerSection").then((m) => ({
    default: m.PyqAnalyzerSection,
  }))
);
const QuizzesSection = lazy(() =>
  import("../components/quizzes/QuizzesSection").then((m) => ({
    default: m.QuizzesSection,
  }))
);
const AdaptivePracticeSection = lazy(() =>
  import("../components/adaptive/AdaptivePracticeSection").then((m) => ({
    default: m.AdaptivePracticeSection,
  }))
);
const MistakeNotebookSection = lazy(() =>
  import("../components/mistakes/MistakeNotebookSection").then((m) => ({
    default: m.MistakeNotebookSection,
  }))
);
const RevisionSection = lazy(() =>
  import("../components/revision/RevisionSection").then((m) => ({
    default: m.RevisionSection,
  }))
);
const SettingsSection = lazy(() =>
  import("../components/settings/SettingsSection").then((m) => ({
    default: m.SettingsSection,
  }))
);
const SubjectsSection = lazy(() =>
  import("../components/subjects/SubjectsSection").then((m) => ({
    default: m.SubjectsSection,
  }))
);
const SyllabusAnalyzerSection = lazy(() =>
  import("../components/syllabus/SyllabusAnalyzerSection").then((m) => ({
    default: m.SyllabusAnalyzerSection,
  }))
);
const VivaSection = lazy(() =>
  import("../components/viva/VivaSection").then((m) => ({
    default: m.VivaSection,
  }))
);

function SectionFallback() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading module">
      <Skeleton className="h-28 w-full rounded-3xl" />
      <div className="grid gap-4 sm:grid-cols-2">
        <Skeleton className="h-44 w-full rounded-2xl" />
        <Skeleton className="h-44 w-full rounded-2xl" />
      </div>
    </div>
  );
}

export function DashboardPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { subjectId } = useParams();

  const isSubjectsRoute = location.pathname.startsWith("/dashboard/subjects");
  const isMaterialsRoute = location.pathname.startsWith("/dashboard/materials");
  const isSyllabusRoute = location.pathname.startsWith("/dashboard/syllabus");
  const isPyqRoute = location.pathname.startsWith("/dashboard/pyq");
  const isMentorRoute = location.pathname.startsWith("/dashboard/mentor");
  const isQuizzesRoute = location.pathname.startsWith("/dashboard/quizzes");
  const isAdaptiveRoute = location.pathname.startsWith("/dashboard/adaptive");
  const isMistakesRoute = location.pathname.startsWith("/dashboard/mistakes");
  const isMockExamsRoute = location.pathname.startsWith("/dashboard/mock-exams");
  const isExamPrioritiesRoute = location.pathname.startsWith("/dashboard/exam-priorities");
  const isPlannerRoute = location.pathname.startsWith("/dashboard/planner");
  const isVivaRoute = location.pathname.startsWith("/dashboard/viva");
  const isRevisionRoute = location.pathname.startsWith("/dashboard/revision");
  const isSettingsRoute = location.pathname.startsWith("/dashboard/settings");

  const [activeNavId, setActiveNavId] = useState(
    isSubjectsRoute
      ? "subjects"
      : isMaterialsRoute
      ? "materials"
      : isSyllabusRoute
      ? "syllabus"
      : isPyqRoute
      ? "pyq"
      : isMentorRoute
      ? "mentor"
      : isQuizzesRoute
      ? "quizzes"
      : isAdaptiveRoute
      ? "adaptive"
      : isMistakesRoute
      ? "mistakes"
      : isMockExamsRoute
      ? "mock-exams"
      : isExamPrioritiesRoute
      ? "exam-priorities"
      : isPlannerRoute
      ? "planner"
      : isVivaRoute
      ? "viva"
      : isRevisionRoute
      ? "revision"
      : isSettingsRoute
      ? "settings"
      : "overview"
  );
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem("ai-study-pal-sidebar-collapsed") === "1";
    } catch {
      return false;
    }
  });

  const handleToggleSidebar = useCallback(() => {
    setSidebarCollapsed((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem("ai-study-pal-sidebar-collapsed", next ? "1" : "0");
      } catch {
        // Ignore storage errors
      }
      return next;
    });
  }, []);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const [analyticsData, setAnalyticsData] = useState(null);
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
    } else if (location.pathname.startsWith("/dashboard/mentor")) {
      setActiveNavId("mentor");
    } else if (location.pathname.startsWith("/dashboard/quizzes")) {
      setActiveNavId("quizzes");
    } else if (location.pathname.startsWith("/dashboard/adaptive")) {
      setActiveNavId("adaptive");
    } else if (location.pathname.startsWith("/dashboard/mistakes")) {
      setActiveNavId("mistakes");
    } else if (location.pathname.startsWith("/dashboard/mock-exams")) {
      setActiveNavId("mock-exams");
    } else if (location.pathname.startsWith("/dashboard/exam-priorities")) {
      setActiveNavId("exam-priorities");
    } else if (location.pathname.startsWith("/dashboard/planner")) {
      setActiveNavId("planner");
    } else if (location.pathname.startsWith("/dashboard/viva")) {
      setActiveNavId("viva");
    } else if (location.pathname.startsWith("/dashboard/revision")) {
      setActiveNavId("revision");
    } else if (location.pathname.startsWith("/dashboard/settings")) {
      setActiveNavId("settings");
    } else if (location.pathname === "/dashboard") {
      setActiveNavId((prev) =>
        [
          "subjects",
          "materials",
          "syllabus",
          "pyq",
          "mentor",
          "quizzes",
          "adaptive",
          "mistakes",
          "mock-exams",
          "exam-priorities",
          "planner",
          "viva",
          "revision",
          "settings",
        ].includes(prev)
          ? "overview"
          : prev
      );
    }
  }, [location.pathname]);

  const fetchOverviewAnalytics = useCallback(async () => {
    setOverviewLoading(true);
    setOverviewError("");
    try {
      const data = await getAnalyticsOverview();
      setAnalyticsData(data);
    } catch (err) {
      setOverviewError(
        err instanceof Error ? err.message : "Failed to load analytics."
      );
    } finally {
      setOverviewLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOverviewAnalytics();
  }, [fetchOverviewAnalytics]);

  const activeItem =
    DASHBOARD_NAV_ITEMS.find((item) => item.id === activeNavId) ||
    DASHBOARD_NAV_ITEMS[0];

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
    } else if (id === "mentor") {
      navigate("/dashboard/mentor");
    } else if (id === "quizzes") {
      navigate("/dashboard/quizzes");
    } else if (id === "adaptive") {
      navigate("/dashboard/adaptive");
    } else if (id === "mistakes") {
      navigate("/dashboard/mistakes");
    } else if (id === "mock-exams") {
      navigate("/dashboard/mock-exams");
    } else if (id === "exam-priorities") {
      navigate("/dashboard/exam-priorities");
    } else if (id === "planner") {
      navigate("/dashboard/planner");
    } else if (id === "viva") {
      navigate("/dashboard/viva");
    } else if (id === "revision") {
      navigate("/dashboard/revision");
    } else if (id === "settings") {
      navigate("/dashboard/settings");
    } else {
      navigate("/dashboard");
      fetchOverviewAnalytics();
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

  return (
    <div className="min-h-screen text-text-primary flex relative">
      <Sidebar
        activeId={activeNavId}
        onSelect={handleSelectNav}
        collapsed={sidebarCollapsed}
        onToggleCollapse={handleToggleSidebar}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
        user={user}
        onLogout={handleLogout}
        isLoggingOut={isLoggingOut}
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
          <AnimatePresence mode="wait">
            <m.div
              key={activeItem.id}
              initial={pageTransition.initial}
              animate={pageTransition.animate}
              exit={pageTransition.exit}
              className="mx-auto max-w-6xl space-y-6"
            >
            <Suspense fallback={<SectionFallback />}>
              {activeItem.id === "subjects" ? (
              <SubjectsSection
                selectedSubjectId={subjectId || null}
                onClearSelectedSubject={() => {
                  if (subjectId) {
                    navigate("/dashboard/subjects", { replace: true });
                  }
                }}
                onSubjectsChanged={fetchOverviewAnalytics}
              />
            ) : activeItem.id === "materials" ? (
              <MaterialsSection />
            ) : activeItem.id === "syllabus" ? (
              <SyllabusAnalyzerSection />
            ) : activeItem.id === "pyq" ? (
              <PyqAnalyzerSection />
            ) : activeItem.id === "mentor" ? (
              <MentorSection />
            ) : activeItem.id === "quizzes" ? (
              <QuizzesSection />
            ) : activeItem.id === "adaptive" ? (
              <AdaptivePracticeSection />
            ) : activeItem.id === "mistakes" ? (
              <MistakeNotebookSection />
            ) : activeItem.id === "mock-exams" ? (
              <MockExamsSection />
            ) : activeItem.id === "exam-priorities" ? (
              <ExamPrioritiesSection />
            ) : activeItem.id === "planner" ? (
              <PlannerSection />
            ) : activeItem.id === "viva" ? (
              <VivaSection />
            ) : activeItem.id === "revision" ? (
              <RevisionSection />
            ) : activeItem.id === "settings" ? (
              <SettingsSection />
            ) : activeItem.comingSoon ? (
              <ComingSoonPanel
                item={activeItem}
                onReturnToOverview={() => handleSelectNav("overview")}
              />
            ) : (
              <AnalyticsOverview
                user={user}
                data={analyticsData}
                isLoading={overviewLoading}
                error={overviewError}
                onRefresh={fetchOverviewAnalytics}
              />
            )}
            </Suspense>
            </m.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}
