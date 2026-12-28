import { LazyMotion, MotionConfig } from "framer-motion";
import { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { BlueprintRouteTransition } from "./components/blueprint/BlueprintRouteTransition";
import { shouldShowBlueprintIntro } from "./components/blueprint/BlueprintIntro";
import { AmbientMesh } from "./components/ui/AmbientMesh";
import { NewtonCradleLoader } from "./components/ui/NewtonCradleLoader";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";

const LandingPage = lazy(() =>
  import("./pages/LandingPage").then((m) => ({ default: m.LandingPage }))
);
const LoginPage = lazy(() =>
  import("./pages/LoginPage").then((m) => ({ default: m.LoginPage }))
);
const SignupPage = lazy(() =>
  import("./pages/SignupPage").then((m) => ({ default: m.SignupPage }))
);
const VerifyEmailPage = lazy(() =>
  import("./pages/VerifyEmailPage").then((m) => ({ default: m.VerifyEmailPage }))
);
const ForgotPasswordPage = lazy(() =>
  import("./pages/ForgotPasswordPage").then((m) => ({ default: m.ForgotPasswordPage }))
);
const ResetPasswordPage = lazy(() =>
  import("./pages/ResetPasswordPage").then((m) => ({ default: m.ResetPasswordPage }))
);
const PrivacyPolicyPage = lazy(() =>
  import("./pages/PrivacyPolicyPage").then((m) => ({ default: m.PrivacyPolicyPage }))
);
const TermsOfUsePage = lazy(() =>
  import("./pages/TermsOfUsePage").then((m) => ({ default: m.TermsOfUsePage }))
);
const DashboardPage = lazy(() =>
  import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage }))
);

function PageFallback() {
  const isLandingFirstVisit =
    typeof window !== "undefined" &&
    window.location.pathname === "/" &&
    shouldShowBlueprintIntro({ isAuthenticated: false });

  if (isLandingFirstVisit) {
    return (
      <div
        aria-label="Preparing AI Study Pal Blueprint"
        className="fixed inset-0 z-[100] flex h-[100dvh] w-full flex-col justify-between overflow-hidden"
        style={{ backgroundColor: "#073DF3" }}
      >
        <div
          aria-hidden="true"
          className="bp-draft-grid pointer-events-none absolute inset-0 opacity-90"
        />
        <div className="relative z-10 flex items-center justify-between px-6 py-6 sm:px-10">
          <span className="font-display text-lg font-bold tracking-tight" style={{ color: "#ffffff" }}>
            AI Study Pal
          </span>
        </div>
        <div className="relative z-10 px-6 pb-8 sm:px-10">
          <div className="h-[2px] w-full overflow-hidden rounded-full bg-white/25" />
        </div>
      </div>
    );
  }

  return (
    <main className="min-h-screen flex items-center justify-center p-6 text-text-muted">
      <div className="glass-surface w-full max-w-sm rounded-3xl p-8">
        <NewtonCradleLoader
          size="md"
          label="Loading AI Study Pal..."
          description="Preparing your adaptive workspace."
        />
      </div>
    </main>
  );
}

function GuestRoute({ children }) {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div
        aria-busy="true"
        aria-label="Checking session"
        className="min-h-screen bg-surface"
      />
    );
  }

  if (user && !user.is_guest) {
    return <Navigate to="/dashboard" replace />;
  }

  return children;
}

const loadMotionFeatures = () =>
  import("./lib/motion-features").then((res) => res.default);

function App() {
  return (
    <ThemeProvider>
      <LazyMotion features={loadMotionFeatures}>
        <MotionConfig reducedMotion="user">
        <AmbientMesh />
        <div className="relative z-10 min-h-screen">
          <BrowserRouter>
          <AuthProvider>
            <Suspense fallback={<PageFallback />}>
              <Routes>
                <Route
                  path="/"
                  element={
                    <BlueprintRouteTransition>
                      <LandingPage />
                    </BlueprintRouteTransition>
                  }
                />
                <Route
                  path="/login"
                  element={
                    <GuestRoute>
                      <BlueprintRouteTransition>
                        <LoginPage />
                      </BlueprintRouteTransition>
                    </GuestRoute>
                  }
                />
                <Route
                  path="/signup"
                  element={
                    <GuestRoute>
                      <BlueprintRouteTransition>
                        <SignupPage />
                      </BlueprintRouteTransition>
                    </GuestRoute>
                  }
                />
                <Route
                  path="/verify-email"
                  element={
                    <GuestRoute>
                      <BlueprintRouteTransition>
                        <VerifyEmailPage />
                      </BlueprintRouteTransition>
                    </GuestRoute>
                  }
                />
                <Route
                  path="/forgot-password"
                  element={
                    <GuestRoute>
                      <BlueprintRouteTransition>
                        <ForgotPasswordPage />
                      </BlueprintRouteTransition>
                    </GuestRoute>
                  }
                />
                <Route
                  path="/reset-password"
                  element={
                    <BlueprintRouteTransition>
                      <ResetPasswordPage />
                    </BlueprintRouteTransition>
                  }
                />
                <Route
                  path="/privacy"
                  element={
                    <BlueprintRouteTransition>
                      <PrivacyPolicyPage />
                    </BlueprintRouteTransition>
                  }
                />
                <Route
                  path="/terms"
                  element={
                    <BlueprintRouteTransition>
                      <TermsOfUsePage />
                    </BlueprintRouteTransition>
                  }
                />
                <Route
                  path="/dashboard"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/readiness"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/subjects"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/subjects/:subjectId"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/materials"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/syllabus"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/pyq"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/mentor"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/quizzes"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/adaptive"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/mistakes"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/mock-exams"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/exam-priorities"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/planner"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/viva"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/revision"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/dashboard/settings"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route path="*" element={<Navigate to="/dashboard" replace />} />
              </Routes>
            </Suspense>
          </AuthProvider>
          </BrowserRouter>
        </div>
        </MotionConfig>
      </LazyMotion>
    </ThemeProvider>
  );
}

export default App;
