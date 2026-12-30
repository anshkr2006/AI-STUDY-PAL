import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MotionConfig } from "framer-motion";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Sidebar } from "../components/dashboard/Sidebar";
import { FEEDBACK_FORM_URL } from "../config/feedback";
import { LandingPage } from "../pages/LandingPage";

const mockAuth = {
  user: null,
  isLoading: false,
  startGuestDemo: vi.fn(),
};

vi.mock("../context/AuthContext", () => ({
  useAuth: () => mockAuth,
}));

vi.mock("../context/ThemeContext", () => ({
  useTheme: () => ({ theme: "dark", toggleTheme: vi.fn() }),
}));

describe("Phase 8N.5 — Google Feedback Form Integration", () => {
  beforeEach(() => {
    window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
    window.sessionStorage.setItem("ai-study-pal-landing-v2-intro-seen", "1");
    window.sessionStorage.setItem("asp_entry_modal_dismissed_v1", "1");
    mockAuth.user = null;
  });

  afterEach(() => {
    cleanup();
    window.sessionStorage.clear();
    vi.clearAllMocks();
  });

  it("centralizes the exact feedback URL without tracking parameters", () => {
    expect(FEEDBACK_FORM_URL).toBe("https://forms.gle/ChAinnox3MtbYWQj7");
    expect(FEEDBACK_FORM_URL).not.toContain("?");
  });

  it("renders Give Feedback in Dashboard Sidebar for expanded, collapsed, registered, and guest states", () => {
    const { rerender } = render(
      <MotionConfig reducedMotion="user">
        <Sidebar
          activeId="overview"
          onSelect={vi.fn()}
          collapsed={false}
          onToggleCollapse={vi.fn()}
          mobileOpen={false}
          onCloseMobile={vi.fn()}
          user={{ id: 1, name: "Registered User", email: "reg@example.com", is_guest: false }}
          onOpenSettings={vi.fn()}
          onLogout={vi.fn()}
          isLoggingOut={false}
        />
      </MotionConfig>,
    );

    const expandedLink = screen.getByRole("link", { name: "Give Feedback" });
    expect(expandedLink).toHaveAttribute("href", FEEDBACK_FORM_URL);
    expect(expandedLink).toHaveAttribute("target", "_blank");
    expect(expandedLink).toHaveAttribute("rel", "noopener noreferrer");

    rerender(
      <MotionConfig reducedMotion="user">
        <Sidebar
          activeId="overview"
          onSelect={vi.fn()}
          collapsed
          onToggleCollapse={vi.fn()}
          mobileOpen={false}
          onCloseMobile={vi.fn()}
          user={{ id: 2, name: "Guest Explorer", is_guest: true }}
          onLogout={vi.fn()}
          isLoggingOut={false}
        />
      </MotionConfig>,
    );

    const collapsedLink = screen.getByRole("link", { name: "Give Feedback" });
    expect(collapsedLink).toHaveAttribute("href", FEEDBACK_FORM_URL);
    expect(collapsedLink).toHaveAttribute("target", "_blank");
    expect(collapsedLink).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("renders Feedback link in LandingPage footer and Share Your Experience after Guest Demo exit", () => {
    render(
      <MotionConfig reducedMotion="user">
        <MemoryRouter initialEntries={[{ pathname: "/", state: { guestDemoExited: true } }]}>
          <LandingPage />
        </MemoryRouter>
      </MotionConfig>,
    );

    const footerLink = screen.getByRole("link", { name: "Feedback" });
    expect(footerLink).toHaveAttribute("href", FEEDBACK_FORM_URL);
    expect(footerLink).toHaveAttribute("target", "_blank");
    expect(footerLink).toHaveAttribute("rel", "noopener noreferrer");

    const exitLink = screen.getByRole("link", { name: "Share Your Experience" });
    expect(exitLink).toHaveAttribute("href", FEEDBACK_FORM_URL);
    expect(exitLink).toHaveAttribute("target", "_blank");
    expect(exitLink).toHaveAttribute("rel", "noopener noreferrer");

    fireEvent.click(screen.getByRole("button", { name: "Dismiss demo exit notice" }));
    expect(screen.queryByRole("link", { name: "Share Your Experience" })).toBeNull();
  });
});
