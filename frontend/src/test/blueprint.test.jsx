import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  BLUEPRINT_INTRO_KEY,
  BlueprintIntro,
  markBlueprintIntroSeen,
  shouldShowBlueprintIntro,
} from "../components/blueprint/BlueprintIntro";
import { LANDING_V2_INTRO_KEY } from "../components/landing/intro/introConfig";
import { ThemeProvider } from "../context/ThemeContext";

vi.mock("gsap", () => {
  const tl = {
    to: () => tl,
    fromTo: () => tl,
  };
  return {
    default: {
      registerPlugin: () => {},
      set: () => {},
      to: () => {},
      fromTo: () => {},
      timeline: () => tl,
    },
  };
});

vi.mock("gsap/ScrollTrigger", () => ({
  ScrollTrigger: {},
}));

vi.mock("@gsap/react", () => ({
  useGSAP: () => {},
}));

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ user: null, isLoading: false }),
}));

vi.mock("framer-motion", () => ({
  m: {
    div: ({ children, className, style }) => (
      <div className={className} style={style}>
        {children}
      </div>
    ),
    nav: ({ children, className, "aria-label": ariaLabel, onMouseLeave }) => (
      <nav className={className} aria-label={ariaLabel} onMouseLeave={onMouseLeave}>
        {children}
      </nav>
    ),
    a: ({ children, className, href, onClick, style }) => (
      <a className={className} href={href} onClick={onClick} style={style}>
        {children}
      </a>
    ),
    span: ({ children, className, style }) => (
      <span className={className} style={style}>
        {children}
      </span>
    ),
    svg: ({ children, className }) => <svg className={className}>{children}</svg>,
  },
}));

describe("Blueprint experience", () => {
  afterEach(() => {
    window.sessionStorage.clear();
  });

  it("skips intro for authenticated users and persists session flag", () => {
    expect(shouldShowBlueprintIntro({ isAuthenticated: true })).toBe(false);
    expect(shouldShowBlueprintIntro({ isAuthenticated: false })).toBe(true);
    markBlueprintIntroSeen();
    expect(window.sessionStorage.getItem(BLUEPRINT_INTRO_KEY)).toBe("1");
    expect(shouldShowBlueprintIntro({ isAuthenticated: false })).toBe(false);
  });

  it("completes immediately when Skip Intro is clicked", async () => {
    const onComplete = vi.fn();
    render(<BlueprintIntro onComplete={onComplete} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Skip Intro" }));
    expect(onComplete).toHaveBeenCalledTimes(1);
    expect(window.sessionStorage.getItem(BLUEPRINT_INTRO_KEY)).toBe("1");
  });

  it("renders Blueprint hero, CTA destinations, and interactive quiz demo", async () => {
    window.sessionStorage.setItem(BLUEPRINT_INTRO_KEY, "1");
    window.sessionStorage.setItem(LANDING_V2_INTRO_KEY, "1");
    const { LandingPage } = await import("../pages/LandingPage");
    render(
      <ThemeProvider>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </ThemeProvider>
    );

    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/Study with.*a plan\./i);
    expect(screen.getByRole("link", { name: /Build my plan/i })).toHaveAttribute("href", "/signup");
    expect(screen.getAllByRole("link", { name: /^Login$/i })[0]).toHaveAttribute("href", "/login");

    // Interactive quiz switches feedback when wrong option clicked
    await userEvent.setup().click(screen.getByRole("button", { name: /magnetic domains/i }));
    expect(screen.getByText(/Try again:/i)).toBeVisible();
  });
});
