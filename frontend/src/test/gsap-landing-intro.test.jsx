import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BLUEPRINT_INTRO_KEY } from "../components/blueprint/BlueprintIntro";
import { CinematicIntro } from "../components/landing/intro/CinematicIntro";
import {
  LANDING_V2_INTRO_KEY,
  clearCinematicIntroSeen,
  isLandingV2Enabled,
  markCinematicIntroSeen,
  shouldShowCinematicIntro,
} from "../components/landing/intro/introConfig";
import { ThemeProvider } from "../context/ThemeContext";
import { LandingPage } from "../pages/LandingPage";

const authState = { user: null, isLoading: false };

vi.mock("../context/AuthContext", () => ({
  useAuth: () => authState,
}));

function mockMatchMedia(reduced = false) {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: vi.fn().mockImplementation((query) => ({
      matches: query.includes("prefers-reduced-motion: reduce") ? reduced : false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
}

function renderLanding() {
  return render(
    <ThemeProvider>
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>
    </ThemeProvider>
  );
}

describe("Landing Experience V2 — GSAP Cinematic Intro", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    delete window.__AI_STUDY_PAL_LANDING_V2__;
    authState.user = null;
    authState.isLoading = false;
    mockMatchMedia(false);
  });

  afterEach(() => {
    cleanup();
    delete window.__AI_STUDY_PAL_LANDING_V2__;
    document.body.style.overflow = "";
  });

  it("is enabled by default and respects explicit feature flag overrides", () => {
    expect(isLandingV2Enabled()).toBe(true);
    expect(shouldShowCinematicIntro({ isAuthenticated: false })).toBe(true);

    window.__AI_STUDY_PAL_LANDING_V2__ = false;
    expect(isLandingV2Enabled()).toBe(false);
    expect(shouldShowCinematicIntro({ isAuthenticated: false })).toBe(false);

    window.__AI_STUDY_PAL_LANDING_V2__ = true;
    expect(isLandingV2Enabled()).toBe(true);
    expect(shouldShowCinematicIntro({ isAuthenticated: false })).toBe(true);
  });

  it("bypasses cinematic intro for authenticated users, reduced motion, and repeat session visits", () => {
    window.__AI_STUDY_PAL_LANDING_V2__ = true;

    expect(shouldShowCinematicIntro({ isAuthenticated: true })).toBe(false);

    markCinematicIntroSeen();
    expect(shouldShowCinematicIntro({ isAuthenticated: false })).toBe(false);

    clearCinematicIntroSeen();
    mockMatchMedia(true);
    expect(shouldShowCinematicIntro({ isAuthenticated: false })).toBe(false);
  });

  it("does not mount cinematic intro when feature flag is disabled", async () => {
    window.__AI_STUDY_PAL_LANDING_V2__ = false;
    renderLanding();

    expect(screen.getByTestId("blueprint-intro")).toBeInTheDocument();
    expect(screen.queryByTestId("cinematic-intro")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /skip intro/i }));

    await waitFor(() => {
      expect(screen.queryByTestId("blueprint-intro")).not.toBeInTheDocument();
    });
    expect(screen.queryByTestId("cinematic-intro")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /study with/i })).toBeInTheDocument();
  });

  it("starts cinematic intro only after original 0-100% loader completes when enabled", async () => {
    window.__AI_STUDY_PAL_LANDING_V2__ = true;
    renderLanding();

    // Original loader runs first; cinematic intro is not active yet
    expect(screen.getByTestId("blueprint-intro")).toBeInTheDocument();
    expect(screen.queryByTestId("cinematic-intro")).not.toBeInTheDocument();

    // Finish original loader
    fireEvent.click(screen.getByRole("button", { name: /skip intro/i }));

    const cinematic = await screen.findByTestId("cinematic-intro", {}, { timeout: 4000 });
    expect(cinematic).toBeInTheDocument();
    expect(screen.queryByTestId("blueprint-intro")).not.toBeInTheDocument();
  });

  it("supports Skip intro, Escape key, Pause/Resume, and body scroll-lock cleanup", () => {
    const onComplete = vi.fn();
    const { unmount } = render(<CinematicIntro onComplete={onComplete} />);

    expect(document.body.style.overflow).toBe("hidden");

    const pauseBtn = screen.getByTestId("cinematic-pause-btn");
    expect(pauseBtn).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(pauseBtn);
    expect(pauseBtn).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(pauseBtn);
    expect(pauseBtn).toHaveAttribute("aria-pressed", "false");

    fireEvent.keyDown(window, { key: "Escape" });
    expect(onComplete).toHaveBeenCalledTimes(1);
    expect(window.sessionStorage.getItem(LANDING_V2_INTRO_KEY)).toBe("1");

    unmount();
    expect(document.body.style.overflow).toBe("");
  });

  it("never blocks authenticated users on LandingPage", () => {
    window.__AI_STUDY_PAL_LANDING_V2__ = true;
    authState.user = { id: 1, name: "Student" };
    renderLanding();

    expect(screen.queryByTestId("blueprint-intro")).not.toBeInTheDocument();
    expect(screen.queryByTestId("cinematic-intro")).not.toBeInTheDocument();
    expect(window.sessionStorage.getItem(BLUEPRINT_INTRO_KEY)).toBeNull();
  });
});
