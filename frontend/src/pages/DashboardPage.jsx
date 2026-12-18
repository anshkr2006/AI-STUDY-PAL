import { motion } from "framer-motion";
import { useCallback, useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { getAnalyticsOverview } from "../api/analytics";
import { AnalyticsOverview } from "../components/dashboard/AnalyticsOverview";
import { ComingSoonPanel } from "../components/dashboard/ComingSoonPanel";
import { DashboardHeader } from "../components/dashboard/DashboardHeader";
import { Sidebar } from "../components/dashboard/Sidebar";
import { MaterialsSection } from "../components/materials/MaterialsSection";
import { PlannerSection } from "../components/planner/PlannerSection";
import { PyqAnalyzerSection } from "../components/pyq/PyqAnalyzerSection";
import { QuizzesSection } from "../components/quizzes/QuizzesSection";
import { RevisionSection } from "../components/revision/RevisionSection";
import { SettingsSection } from "../components/settings/SettingsSection";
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
      : isQuizzesRoute
      ? "quizzes"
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
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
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
    } else if (location.pathname.startsWith("/dashboard/quizzes")) {
      setActiveNavId("quizzes");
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
          "quizzes",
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
    } else if (id === "quizzes") {
      navigate("/dashboard/quizzes");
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
          <motion.div
            key={activeItem.id}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.18 }}
            className="mx-auto max-w-6xl space-y-6"
          >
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
            ) : activeItem.id === "quizzes" ? (
              <QuizzesSection />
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
          </motion.div>
        </main>
      </div>
    </div>
  );
}
