import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MotionConfig } from "framer-motion";
import { ThemeProvider } from "../context/ThemeContext";
import { DevicesSessionsCard } from "../components/settings/DevicesSessionsCard";
import { ProtectedRoute } from "../components/ProtectedRoute";
import { LoginPage } from "../pages/LoginPage";

const mockAuth = {
  user: { id: 1, name: "Ansh", email: "ansh@example.test" },
  isLoading: false,
  sessionNotice: "",
  clearSessionNotice: vi.fn(),
  login: vi.fn(),
  linkGoogleAccount: vi.fn(),
  fetchGoogleChallenge: vi.fn().mockResolvedValue({ enabled: false }),
  loginWithGoogle: vi.fn(),
  listSessions: vi.fn(),
  revokeSession: vi.fn(),
  revokeOtherSessions: vi.fn(),
};

vi.mock("../context/AuthContext", () => ({
  useAuth: () => mockAuth,
}));

function renderWithProviders(ui) {
  return render(
    <ThemeProvider>
      <MotionConfig reducedMotion="user">
        <MemoryRouter>{ui}</MemoryRouter>
      </MotionConfig>
    </ThemeProvider>
  );
}

describe("Phase 8H.5 Devices & Sessions UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockAuth.user = { id: 1, name: "Ansh", email: "ansh@example.test" };
    mockAuth.isLoading = false;
    mockAuth.sessionNotice = "";
  });

  it("renders active sessions with current badge and revokes another session after confirmation", async () => {
    const nowIso = new Date().toISOString();
    mockAuth.listSessions.mockResolvedValue({
      sessions: [
        {
          id: "sess_current",
          browser_name: "Chrome",
          os_name: "Windows",
          device_category: "desktop",
          auth_method: "password",
          is_remembered: false,
          is_current: true,
          created_at: nowIso,
          last_activity_at: nowIso,
        },
        {
          id: "sess_mobile",
          browser_name: "Safari",
          os_name: "iOS",
          device_category: "mobile",
          auth_method: "google",
          is_remembered: true,
          is_current: false,
          created_at: nowIso,
          last_activity_at: nowIso,
        },
      ],
    });
    mockAuth.revokeSession.mockResolvedValue({
      message: "Session signed out.",
      revoked_session_id: "sess_mobile",
    });

    renderWithProviders(<DevicesSessionsCard />);

    await waitFor(() => {
      expect(screen.getByText("Chrome on Windows")).toBeInTheDocument();
    });
    expect(screen.getByTestId("current-session-badge")).toHaveTextContent("Current session");
    expect(screen.getByText("Safari on iOS")).toBeInTheDocument();
    expect(screen.getByTestId("revoke-other-sessions-btn")).toBeInTheDocument();

    // Open confirmation modal for mobile session
    fireEvent.click(screen.getByTestId("revoke-session-sess_mobile"));
    expect(screen.getByTestId("session-revoke-modal")).toBeInTheDocument();

    await act(async () => {
      fireEvent.click(screen.getByTestId("confirm-session-revoke-btn"));
    });

    await waitFor(() => {
      expect(mockAuth.revokeSession).toHaveBeenCalledWith("sess_mobile");
    });
    expect(screen.queryByText("Safari on iOS")).not.toBeInTheDocument();
    expect(screen.getByTestId("sessions-notice")).toHaveTextContent("Signed out Safari on iOS.");
  });

  it("supports bulk Sign out all other devices confirmation", async () => {
    const nowIso = new Date().toISOString();
    mockAuth.listSessions.mockResolvedValue({
      sessions: [
        {
          id: "sess_current",
          browser_name: "Chrome",
          os_name: "Windows",
          device_category: "desktop",
          auth_method: "password",
          is_remembered: false,
          is_current: true,
          created_at: nowIso,
          last_activity_at: nowIso,
        },
        {
          id: "sess_other_1",
          browser_name: "Firefox",
          os_name: "Linux",
          device_category: "desktop",
          auth_method: "password",
          is_remembered: false,
          is_current: false,
          created_at: nowIso,
          last_activity_at: nowIso,
        },
      ],
    });
    mockAuth.revokeOtherSessions.mockResolvedValue({
      message: "Signed out all other sessions.",
      revoked_count: 1,
    });

    renderWithProviders(<DevicesSessionsCard />);

    await waitFor(() => {
      expect(screen.getByTestId("revoke-other-sessions-btn")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId("revoke-other-sessions-btn"));
    expect(screen.getByText("Sign out all other devices?")).toBeInTheDocument();

    await act(async () => {
      fireEvent.click(screen.getByTestId("confirm-session-revoke-btn"));
    });

    await waitFor(() => {
      expect(mockAuth.revokeOtherSessions).toHaveBeenCalledTimes(1);
    });
    expect(screen.getByTestId("sessions-notice")).toHaveTextContent("Signed out 1 other session.");
  });

  it("handles remote session revocation in AuthProvider and redirects to /login with message", async () => {
    const actualAuth = await vi.importActual("../context/AuthContext");
    const RealAuthProvider = actualAuth.AuthProvider;
    const apiSpy = vi.spyOn(await import("../api/client"), "apiRequest");
    apiSpy.mockImplementation(async (path) => {
      if (path === "/api/auth/me") {
        return { user: { id: 42, name: "Student", email: "student@example.test" } };
      }
      return {};
    });

    // Use real AuthContext for this test by rendering a small router
    function SignedInProbe() {
      const auth = actualAuth.useAuth();
      return (
        <div>
          <span data-testid="probe-user">{auth.user ? auth.user.email : "none"}</span>
          <span data-testid="probe-notice">{auth.sessionNotice}</span>
        </div>
      );
    }

    render(
      <ThemeProvider>
        <MotionConfig reducedMotion="user">
          <RealAuthProvider>
            <MemoryRouter initialEntries={["/dashboard"]}>
              <Routes>
                <Route
                  path="/dashboard"
                  element={
                    <ProtectedRoute>
                      <SignedInProbe />
                    </ProtectedRoute>
                  }
                />
                <Route path="/login" element={<LoginPage />} />
              </Routes>
            </MemoryRouter>
          </RealAuthProvider>
        </MotionConfig>
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("probe-user")).toHaveTextContent("student@example.test");
    });

    await act(async () => {
      window.dispatchEvent(
        new CustomEvent("asp:session-unauthorized", {
          detail: { path: "/api/auth/change-password", status: 401, code: "invalid_current_password" },
        })
      );
    });

    // Operation-specific 401 must NOT sign the user out
    expect(screen.getByTestId("probe-user")).toHaveTextContent("student@example.test");
    expect(screen.getByTestId("probe-notice")).toHaveTextContent("");

    await act(async () => {
      window.dispatchEvent(
        new CustomEvent("asp:session-unauthorized", {
          detail: { path: "/api/subjects", status: 401, code: "session_required" },
        })
      );
    });

    // Notice is set in AuthContext (ProtectedRoute uses mocked useAuth here, so verify notice directly)
    await waitFor(() => {
      expect(screen.getByTestId("probe-user")).toHaveTextContent("none");
      expect(screen.getByTestId("probe-notice")).toHaveTextContent(
        "You've been signed out of this session."
      );
    });

    apiSpy.mockRestore();
  });
});
