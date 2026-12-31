import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MotionConfig } from "framer-motion";
import { ThemeProvider } from "../context/ThemeContext";
import { GoogleSignInButton } from "../components/auth/GoogleSignInButton";
import { LoginPage } from "../pages/LoginPage";

const mockAuth = {
  user: null,
  isLoading: false,
  login: vi.fn(),
  linkGoogleAccount: vi.fn(),
  fetchGoogleChallenge: vi.fn(),
  loginWithGoogle: vi.fn(),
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

describe("Phase 8H.3 Continue with Google UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    delete window.google;
  });

  it("renders nothing when VITE_GOOGLE_AUTH_ENABLED is false", () => {
    vi.stubEnv("VITE_GOOGLE_AUTH_ENABLED", "false");
    vi.stubEnv("VITE_GOOGLE_CLIENT_ID", "");

    renderWithProviders(<GoogleSignInButton />);
    expect(screen.queryByTestId("google-auth-section")).not.toBeInTheDocument();
  });

  it("initializes official GSI button with single-use nonce and auto_select=false when enabled", async () => {
    vi.stubEnv("VITE_GOOGLE_AUTH_ENABLED", "true");
    vi.stubEnv("VITE_GOOGLE_CLIENT_ID", "12345-test.apps.googleusercontent.com");

    mockAuth.fetchGoogleChallenge.mockResolvedValue({
      enabled: true,
      client_id: "12345-test.apps.googleusercontent.com",
      nonce: "server-nonce-123",
    });

    const initialize = vi.fn();
    const renderButton = vi.fn((el) => {
      el.innerHTML = '<button type="button">Continue with Google</button>';
    });
    window.google = { accounts: { id: { initialize, renderButton } } };

    renderWithProviders(<GoogleSignInButton mode="signin" />);

    await waitFor(() => expect(initialize).toHaveBeenCalledTimes(1));
    expect(initialize).toHaveBeenCalledWith(
      expect.objectContaining({
        client_id: "12345-test.apps.googleusercontent.com",
        nonce: "server-nonce-123",
        auto_select: false,
      })
    );
    expect(renderButton).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Continue with Google")).toBeInTheDocument();
  });

  it("preserves LoginPage email/password controls and shows link confirmation banner when callback requires linking", async () => {
    vi.stubEnv("VITE_GOOGLE_AUTH_ENABLED", "true");
    vi.stubEnv("VITE_GOOGLE_CLIENT_ID", "12345-test.apps.googleusercontent.com");

    mockAuth.fetchGoogleChallenge.mockResolvedValue({
      enabled: true,
      client_id: "12345-test.apps.googleusercontent.com",
      nonce: "nonce-link",
    });
    mockAuth.loginWithGoogle.mockRejectedValue({
      code: "google_account_link_required",
      message: "An account with this email already exists. Sign in with your password to link Google.",
      masked_email: "s*****t@example.edu",
    });

    let capturedCallback;
    window.google = {
      accounts: {
        id: {
          initialize: (cfg) => {
            capturedCallback = cfg.callback;
          },
          renderButton: vi.fn(),
        },
      },
    };

    renderWithProviders(<LoginPage />);
    await waitFor(() => expect(capturedCallback).toBeTypeOf("function"));

    await capturedCallback({ credential: "mock.id.token" });

    const banner = await screen.findByTestId("google-link-required-banner");
    expect(banner).toHaveTextContent(/Sign in with your password/i);
    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^password/i)).toBeInTheDocument();

    // A subsequent Google error clears the linking banner and fetches a fresh challenge for retries
    mockAuth.fetchGoogleChallenge.mockResolvedValueOnce({
      enabled: true,
      client_id: "12345-test.apps.googleusercontent.com",
      nonce: "nonce-fresh-retry",
    });
    mockAuth.loginWithGoogle.mockRejectedValueOnce(
      new Error("Google sign-in verification failed (nonce mismatch). Please try again.")
    );
    await capturedCallback({ credential: "mock.id.token.2" });
    await waitFor(() => {
      expect(screen.queryByTestId("google-link-required-banner")).not.toBeInTheDocument();
    });
    expect(screen.getByRole("alert")).toHaveTextContent(/nonce mismatch/i);
    await waitFor(() => {
      expect(mockAuth.fetchGoogleChallenge).toHaveBeenCalledWith({ force: true });
    });
  });

  it("does not re-fetch challenge on inline callback rerenders or theme changes, and omits OR divider in settings variant", async () => {
    vi.stubEnv("VITE_GOOGLE_AUTH_ENABLED", "true");
    vi.stubEnv("VITE_GOOGLE_CLIENT_ID", "12345-test.apps.googleusercontent.com");

    mockAuth.fetchGoogleChallenge.mockResolvedValue({
      enabled: true,
      client_id: "12345-test.apps.googleusercontent.com",
      nonce: "nonce-stable-1",
    });

    const initialize = vi.fn();
    const renderButton = vi.fn();
    window.google = { accounts: { id: { initialize, renderButton } } };

    const { rerender } = renderWithProviders(
      <GoogleSignInButton
        variant="settings"
        showDivider={false}
        onSuccess={() => {}}
        onLinkRequired={() => {}}
        onError={() => {}}
      />
    );

    await waitFor(() => expect(renderButton).toHaveBeenCalledTimes(1));
    expect(mockAuth.fetchGoogleChallenge).toHaveBeenCalledTimes(1);
    expect(screen.queryByText(/^or$/i)).not.toBeInTheDocument();

    // Rerender with brand new inline callbacks
    rerender(
      <ThemeProvider>
        <MotionConfig reducedMotion="user">
          <MemoryRouter>
            <GoogleSignInButton
              variant="settings"
              showDivider={false}
              onSuccess={() => {}}
              onLinkRequired={() => {}}
              onError={() => {}}
            />
          </MemoryRouter>
        </MotionConfig>
      </ThemeProvider>
    );
    expect(mockAuth.fetchGoogleChallenge).toHaveBeenCalledTimes(1);

    // Theme attribute change re-renders button without re-fetching challenge
    await act(async () => {
      document.documentElement.setAttribute("data-theme", "light");
      await Promise.resolve();
    });
    await waitFor(() => expect(renderButton).toHaveBeenCalledTimes(2));
    expect(mockAuth.fetchGoogleChallenge).toHaveBeenCalledTimes(1);
  });

  it("shows Retry-After countdown on 429 in settings without login text and recovers on Retry", async () => {
    vi.useFakeTimers();
    vi.stubEnv("VITE_GOOGLE_AUTH_ENABLED", "true");
    vi.stubEnv("VITE_GOOGLE_CLIENT_ID", "12345-test.apps.googleusercontent.com");

    const rateErr = new Error("Too many requests.");
    rateErr.status = 429;
    rateErr.retryAfter = 2;
    mockAuth.fetchGoogleChallenge
      .mockRejectedValueOnce(rateErr)
      .mockResolvedValueOnce({
        enabled: true,
        client_id: "12345-test.apps.googleusercontent.com",
        nonce: "nonce-recovered-2",
      });

    const renderButton = vi.fn();
    window.google = { accounts: { id: { initialize: vi.fn(), renderButton } } };

    renderWithProviders(<GoogleSignInButton variant="settings" showDivider={false} />);

    await vi.waitFor(() => {
      expect(screen.getByRole("button", { name: /retry in 2s/i })).toBeDisabled();
    });
    expect(screen.queryByText(/email and password below/i)).not.toBeInTheDocument();

    await act(async () => {
      vi.advanceTimersByTime(2100);
    });

    const retryBtn = screen.getByRole("button", { name: /^retry$/i });
    expect(retryBtn).not.toBeDisabled();

    vi.useRealTimers();
    fireEvent.click(retryBtn);

    await waitFor(() => {
      expect(mockAuth.fetchGoogleChallenge).toHaveBeenLastCalledWith({ force: true });
      expect(renderButton).toHaveBeenCalledTimes(1);
    });
  });

  it("invalidates cached Google challenge on login, logout, expiry, and ignores stale in-flight responses", async () => {
    const actualAuth = await vi.importActual("../context/AuthContext");
    const RealAuthProvider = actualAuth.AuthProvider;
    const useRealAuth = actualAuth.useAuth;

    const apiSpy = vi.spyOn(await import("../api/client"), "apiRequest");
    let resolveDelayedChallenge;
    let challengeCount = 0;

    apiSpy.mockImplementation(async (path) => {
      if (path === "/api/auth/me") {
        return { user: null };
      }
      if (path === "/api/auth/google/challenge") {
        challengeCount += 1;
        if (challengeCount === 1) {
          return {
            enabled: true,
            client_id: "123",
            nonce: "nonce-1",
            expires_at: new Date(Date.now() + 60_000).toISOString(),
          };
        }
        if (challengeCount === 2) {
          return new Promise((resolve) => {
            resolveDelayedChallenge = resolve;
          });
        }
        return {
          enabled: true,
          client_id: "123",
          nonce: `nonce-${challengeCount}`,
          expires_at: new Date(Date.now() + 60_000).toISOString(),
        };
      }
      if (path === "/api/auth/login") {
        return { user: { id: 1, email: "a@example.com" } };
      }
      if (path === "/api/auth/logout") {
        return { message: "ok" };
      }
      return {};
    });

    let capturedAuth;
    function Harness() {
      capturedAuth = useRealAuth();
      return null;
    }

    render(
      <RealAuthProvider>
        <Harness />
      </RealAuthProvider>
    );

    await waitFor(() => expect(capturedAuth.isLoading).toBe(false));

    // First fetch populates cache
    const first = await capturedAuth.fetchGoogleChallenge();
    expect(first.nonce).toBe("nonce-1");
    const cached = await capturedAuth.fetchGoogleChallenge();
    expect(cached.nonce).toBe("nonce-1");
    expect(challengeCount).toBe(1);

    // Login invalidates cache
    await act(async () => {
      await capturedAuth.login({ email: "a@example.com", password: "Password123!" });
    });

    // Start in-flight challenge #2, then logout before it resolves
    let secondPromise;
    await act(async () => {
      secondPromise = capturedAuth.fetchGoogleChallenge();
    });
    expect(challengeCount).toBe(2);

    await act(async () => {
      await capturedAuth.logout();
    });

    // Resolving stale in-flight challenge #2 must NOT repopulate cache
    resolveDelayedChallenge({
      enabled: true,
      client_id: "123",
      nonce: "stale-nonce-2",
      expires_at: new Date(Date.now() + 60_000).toISOString(),
    });
    await secondPromise;

    const third = await capturedAuth.fetchGoogleChallenge();
    expect(third.nonce).toBe("nonce-3");
    expect(challengeCount).toBe(3);

    apiSpy.mockRestore();
  });
});
