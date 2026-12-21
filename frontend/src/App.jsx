import { LazyMotion, MotionConfig } from "framer-motion";
import { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { BlueprintRouteTransition } from "./components/blueprint/BlueprintRouteTransition";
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
const DashboardPage = lazy(() =>
  import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage }))
);

function PageFallback() {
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
    return <PageFallback />;
  }

  if (user) {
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
                  path="/dashboard"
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
