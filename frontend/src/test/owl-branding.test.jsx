import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BrandLogo } from "../components/branding/BrandLogo";
import { OwlLogo } from "../components/branding/OwlLogo";
import { ThemeProvider } from "../context/ThemeContext";
import { LoginPage } from "../pages/LoginPage";
import { SignupPage } from "../pages/SignupPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    user: null,
    isLoading: false,
    login: vi.fn(),
    register: vi.fn(),
  }),
}));

function mockMatchMedia({ reduced = false, touchOnly = false } = {}) {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: vi.fn().mockImplementation((query) => {
      let matches = false;
      if (query.includes("prefers-reduced-motion: reduce")) matches = reduced;
      if (query.includes("hover: none") && query.includes("pointer: coarse")) matches = touchOnly;
      if (query.includes("any-pointer: fine")) matches = !touchOnly;
      return {
        matches,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      };
    }),
  });
}

describe("Official Concept 02 Owl Brand Identity", () => {
  beforeEach(() => {
    mockMatchMedia({ reduced: false, touchOnly: false });
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders OwlLogo at supported sizes and variants with accessible labeling", () => {
    const { rerender } = render(<OwlLogo size={16} variant="rounded" label="AI Study Pal" />);
    let svg = screen.getByRole("img", { name: "AI Study Pal" });
    expect(svg).toHaveAttribute("width", "16");
    expect(svg).toHaveAttribute("height", "16");
    expect(svg.querySelector("rect[fill='#073DF3']")).not.toBeNull();

    rerender(<OwlLogo size={512} variant="transparent" decorative />);
    svg = screen.getByTestId("owl-logo");
    expect(svg).toHaveAttribute("width", "512");
    expect(svg).toHaveAttribute("aria-hidden", "true");
    expect(svg.querySelector("rect[fill='#073DF3']")).toBeNull();
  });

  it("renders BrandLogo horizontal wordmark as 'AI Study Pal' without V2 or Blueprint subtitles", () => {
    render(<BrandLogo size={36} />);
    expect(screen.getByText("AI Study Pal")).toBeInTheDocument();
    expect(screen.queryByText(/V2/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Blueprint/i)).not.toBeInTheDocument();
  });

  it("registers pointermove listener when interactive and cleans up listeners/timers on unmount", () => {
    const addSpy = vi.spyOn(window, "addEventListener");
    const removeSpy = vi.spyOn(window, "removeEventListener");

    const { unmount } = render(<OwlLogo size={40} interactive />);
    expect(addSpy).toHaveBeenCalledWith("pointermove", expect.any(Function), { passive: true });

    unmount();
    expect(removeSpy).toHaveBeenCalledWith("pointermove", expect.any(Function));
  });

  it("skips pointer tracking under prefers-reduced-motion: reduce", () => {
    mockMatchMedia({ reduced: true, touchOnly: false });
    const addSpy = vi.spyOn(window, "addEventListener");

    render(<OwlLogo size={40} interactive />);
    const pointerCalls = addSpy.mock.calls.filter(([evt]) => evt === "pointermove");
    expect(pointerCalls).toHaveLength(0);
  });

  it("closes owl eyes on password focus and reopens on blur on LoginPage and SignupPage", () => {
    const { unmount } = render(
      <ThemeProvider>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </ThemeProvider>
    );

    const loginInput = screen.getByLabelText("Password");
    const loginOwls = screen.getAllByTestId("owl-logo");
    expect(loginOwls.every((el) => el.getAttribute("data-eyes-closed") === "false")).toBe(true);

    fireEvent.focus(loginInput);
    expect(loginOwls.every((el) => el.getAttribute("data-eyes-closed") === "true")).toBe(true);

    fireEvent.blur(loginInput);
    expect(loginOwls.every((el) => el.getAttribute("data-eyes-closed") === "false")).toBe(true);
    unmount();

    render(
      <ThemeProvider>
        <MemoryRouter>
          <SignupPage />
        </MemoryRouter>
      </ThemeProvider>
    );

    const signupInput = screen.getByLabelText("Password");
    const signupOwls = screen.getAllByTestId("owl-logo");
    fireEvent.focus(signupInput);
    expect(signupOwls.every((el) => el.getAttribute("data-eyes-closed") === "true")).toBe(true);
    fireEvent.blur(signupInput);
    expect(signupOwls.every((el) => el.getAttribute("data-eyes-closed") === "false")).toBe(true);
  });
});
