import { Suspense, lazy, useCallback, useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { getAnalyticsOverview } from "../api/analytics";
import { CornerSwingTransition } from "../components/blueprint/CornerSwingTransition";
import { AnalyticsOverview } from "../components/dashboard/AnalyticsOverview";
import { ComingSoonPanel } from "../components/dashboard/ComingSoonPanel";
import { DashboardHeader } from "../components/dashboard/DashboardHeader";
import { GuestModeBanner } from "../components/dashboard/GuestModeBanner";
import { GuestWorkspaceCard } from "../components/dashboard/GuestWorkspaceCard";
import { Sidebar } from "../components/dashboard/Sidebar";
import { BlueprintButton, BlueprintPanel } from "../components/blueprint/BlueprintPrimitives";
import { Skeleton } from "../components/ui";
import { DASHBOARD_NAV_ITEMS } from "../config/navigation";
import { useAuth } from "../context/AuthContext";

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
const ReadinessSection = lazy(() =>
  import("../components/readiness/ReadinessSection").then((m) => ({
    default: m.ReadinessSection,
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
  const { user, guestStatus, refreshGuestStatus, refreshUser, exitGuestDemo, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { subjectId } = useParams();

  const guestDismissKey = user?.is_guest ? `asp_guest_welcome_dismissed_${user.id}` : null;
  const guestModeKey = user?.is_guest ? `asp_guest_workspace_mode_${user.id}` : null;

  const [guestCardDismissed, setGuestCardDismissed] = useState(() => {
    if (!guestDismissKey) return false;
    try {
      return window.sessionStorage.getItem(guestDismissKey) === "1";
    } catch {
      return false;
    }
  });
  const [guestWorkspaceMode, setGuestWorkspaceMode] = useState(() => {
    if (!guestModeKey) return "sample";
    try {
      return window.sessionStorage.getItem(guestModeKey) === "personal" ? "personal" : "sample";
    } catch {
      return "sample";
    }
  });

  useEffect(() => {
    if (!user?.is_guest) return;
    try {
      setGuestCardDismissed(window.sessionStorage.getItem(`asp_guest_welcome_dismissed_${user.id}`) === "1");
      setGuestWorkspaceMode(
        window.sessionStorage.getItem(`asp_guest_workspace_mode_${user.id}`) === "personal"
          ? "personal"
          : "sample"
      );
    } catch {
      // Ignore storage errors
    }
  }, [user?.id, user?.is_guest]);

  const setWorkspaceAndPersist = useCallback(
    (mode, dismiss = true) => {
      if (!user?.is_guest) return;
      setGuestWorkspaceMode(mode);
      if (dismiss) setGuestCardDismissed(true);
      try {
        window.sessionStorage.setItem(`asp_guest_workspace_mode_${user.id}`, mode);
        if (dismiss) {
          window.sessionStorage.setItem(`asp_guest_welcome_dismissed_${user.id}`, "1");
        }
      } catch {
        // Ignore storage errors
      }
    },
    [user?.id, user?.is_guest]
  );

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
  const isReadinessRoute = location.pathname.startsWith("/dashboard/readiness");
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
      : isReadinessRoute
      ? "readiness"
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
  const [hasUnsavedSettings, setHasUnsavedSettings] = useState(false);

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
    } else if (location.pathname.startsWith("/dashboard/readiness")) {
      setActiveNavId("readiness");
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
          "readiness",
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

  useEffect(() => {
    if (user?.is_guest) {
      refreshGuestStatus().catch(() => {});
    }
  }, [user?.is_guest, activeNavId, refreshGuestStatus]);

  const activeItem =
    DASHBOARD_NAV_ITEMS.find((item) => item.id === activeNavId) ||
    DASHBOARD_NAV_ITEMS[0];

  useEffect(() => {
    if (activeNavId !== "settings" || !hasUnsavedSettings) return undefined;
    const handlePopState = () => {
      if (window.location.pathname !== "/dashboard/settings") {
        const leave = window.confirm(
          "You have unsaved profile changes. Discard changes and leave?"
        );
        if (!leave) {
          window.history.pushState(null, "", "/dashboard/settings");
          setActiveNavId("settings");
        } else {
          setHasUnsavedSettings(false);
        }
      }
    };
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, [activeNavId, hasUnsavedSettings]);

  const handleSelectNav = (id) => {
    if (
      activeNavId === "settings" &&
      id !== "settings" &&
      hasUnsavedSettings &&
      !window.confirm("You have unsaved profile changes. Discard changes and leave?")
    ) {
      return;
    }
    if (id !== "settings") {
      setHasUnsavedSettings(false);
    }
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
    } else if (id === "readiness") {
      navigate("/dashboard/readiness");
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
      if (user?.is_guest) {
        try {
          window.sessionStorage.setItem("asp_guest_demo_exited", "1");
        } catch {
          // Ignore storage restrictions
        }
        navigate("/", { replace: true, state: { guestDemoExited: true } });
        await exitGuestDemo();
      } else {
        await logout();
        navigate("/login", { replace: true });
      }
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
        onOpenSettings={user?.is_guest ? undefined : () => handleSelectNav("settings")}
        onLogout={handleLogout}
        isLoggingOut={isLoggingOut}
      />

      <div className="flex flex-1 flex-col min-w-0">
        <DashboardHeader
          title={activeItem.label}
          user={user}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
          onOpenSettings={user?.is_guest ? undefined : () => handleSelectNav("settings")}
          onLogout={handleLogout}
          isLoggingOut={isLoggingOut}
        />

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8 overflow-x-clip">
          {user?.is_guest && (
            <>
              <GuestModeBanner
                guestStatus={guestStatus}
                onCreateAccount={async () => {
                  navigate("/signup", { replace: true });
                  await exitGuestDemo();
                }}
                onLogIn={async () => {
                  navigate("/login", { replace: true });
                  await exitGuestDemo();
                }}
                onExitDemo={async () => {
                  try {
                    window.sessionStorage.setItem("asp_guest_demo_exited", "1");
                  } catch {
                    // Ignore storage restrictions
                  }
                  navigate("/", { replace: true, state: { guestDemoExited: true } });
                  await exitGuestDemo();
                }}
                onExpired={() => {
                  refreshUser();
                }}
              />
              <GuestWorkspaceCard
                dismissed={guestCardDismissed}
                workspaceMode={guestWorkspaceMode}
                onContinueExploring={() => {
                  setWorkspaceAndPersist("sample", true);
                }}
                onUploadMaterials={() => {
                  setWorkspaceAndPersist("personal", true);
                  navigate("/dashboard/materials");
                }}
                onSwitchWorkspace={(mode) => {
                  setWorkspaceAndPersist(mode, true);
                  if (mode === "personal" && !isMaterialsRoute && !isPyqRoute) {
                    navigate("/dashboard/materials");
                  } else if (mode === "sample" && (isMaterialsRoute || isPyqRoute)) {
                    navigate("/dashboard");
                  }
                }}
              />
            </>
          )}
          <CornerSwingTransition routeKey={activeItem.id}>
            {(displayedNavId) => {
              const displayedItem =
                DASHBOARD_NAV_ITEMS.find((item) => item.id === displayedNavId) ||
                activeItem;
              return (
                <Suspense fallback={<SectionFallback />}>
                  {displayedNavId === "subjects" ? (
                    <SubjectsSection
                      selectedSubjectId={subjectId || null}
                      onClearSelectedSubject={() => {
                        if (subjectId) {
                          navigate("/dashboard/subjects", { replace: true });
                        }
                      }}
                      onSubjectsChanged={fetchOverviewAnalytics}
                    />
                  ) : displayedNavId === "materials" ? (
                    <MaterialsSection />
                  ) : displayedNavId === "syllabus" ? (
                    <SyllabusAnalyzerSection />
                  ) : displayedNavId === "pyq" ? (
                    <PyqAnalyzerSection />
                  ) : displayedNavId === "mentor" ? (
                    <MentorSection />
                  ) : displayedNavId === "quizzes" ? (
                    <QuizzesSection />
                  ) : displayedNavId === "adaptive" ? (
                    <AdaptivePracticeSection />
                  ) : displayedNavId === "mistakes" ? (
                    <MistakeNotebookSection />
                  ) : displayedNavId === "mock-exams" ? (
                    <MockExamsSection />
                  ) : displayedNavId === "exam-priorities" ? (
                    <ExamPrioritiesSection />
                  ) : displayedNavId === "planner" ? (
                    <PlannerSection />
                  ) : displayedNavId === "readiness" ? (
                    <ReadinessSection />
                  ) : displayedNavId === "viva" ? (
                    <VivaSection />
                  ) : displayedNavId === "revision" ? (
                    <RevisionSection />
                  ) : displayedNavId === "settings" ? (
                    user?.is_guest ? (
                      <BlueprintPanel className="max-w-xl p-6 space-y-4">
                        <h2 className="font-display text-xl font-bold text-text-primary">
                          Account Settings Unavailable in Guest Demo
                        </h2>
                        <p className="text-sm text-text-muted leading-relaxed">
                          Password changes, Google account linking, email verification, data export,
                          and active device management are reserved for registered accounts.
                        </p>
                        <div className="flex flex-wrap gap-2">
                          <BlueprintButton
                            variant="primary"
                            size="sm"
                            onClick={async () => {
                              await exitGuestDemo();
                              navigate("/signup", { replace: true });
                            }}
                          >
                            Create Free Account
                          </BlueprintButton>
                          <BlueprintButton
                            variant="secondary"
                            size="sm"
                            onClick={() => handleSelectNav("overview")}
                          >
                            Back to Demo Dashboard
                          </BlueprintButton>
                        </div>
                      </BlueprintPanel>
                    ) : (
                      <SettingsSection onUnsavedChangesChange={setHasUnsavedSettings} />
                    )
                  ) : displayedItem.comingSoon ? (
                    <ComingSoonPanel
                      item={displayedItem}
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
              );
            }}
          </CornerSwingTransition>
        </main>
      </div>
    </div>
  );
}
