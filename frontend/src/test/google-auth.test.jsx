import { render, screen, waitFor } from "@testing-library/react";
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
  });
});
