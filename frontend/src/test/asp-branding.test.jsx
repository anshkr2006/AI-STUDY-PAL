import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AspLogo } from "../components/branding/AspLogo";
import { BrandLogo } from "../components/branding/BrandLogo";
import { EyeFollow } from "../components/ui/EyeFollow";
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
      if (query.includes("pointer: coarse")) matches = touchOnly;
      if (query.includes("pointer: fine")) matches = !touchOnly;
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

describe("Official Concept 03 ASP Brand Identity & Standalone Interactive Eyes", () => {
  beforeEach(() => {
    mockMatchMedia({ reduced: false, touchOnly: false });
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders AspLogo at supported sizes and variants with accessible labeling", () => {
    const { rerender } = render(<AspLogo size={16} variant="standalone" label="AI Study Pal" />);
    let svg = screen.getByRole("img", { name: "AI Study Pal" });
    expect(svg).toHaveAttribute("width", "16");
    expect(svg).toHaveAttribute("height", "16");
    expect(svg.querySelector("rect[fill='#073DF3']")).toBeNull();

    rerender(<AspLogo size={512} variant="rounded" decorative />);
    svg = screen.getByTestId("asp-logo");
    expect(svg).toHaveAttribute("width", "512");
    expect(svg).toHaveAttribute("aria-hidden", "true");
    expect(svg.querySelector("rect[fill='#073DF3']")).not.toBeNull();
  });

  it("renders BrandLogo as [ASP LOGO] AI Study Pal [INTERACTIVE EYES] without V2 or Blueprint", () => {
    render(<BrandLogo size={42} showEyes />);
    expect(screen.getByTestId("asp-logo")).toBeInTheDocument();
    expect(screen.getByText("AI Study Pal")).toBeInTheDocument();
    expect(screen.getByTestId("eye-follow")).toBeInTheDocument();
    expect(screen.queryByText(/V2/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Blueprint/i)).not.toBeInTheDocument();
  });

  it("registers pointermove on EyeFollow and cleans up listeners on unmount", () => {
    const addSpy = vi.spyOn(window, "addEventListener");
    const removeSpy = vi.spyOn(window, "removeEventListener");

    const { unmount } = render(<EyeFollow size="lg" />);
    expect(addSpy).toHaveBeenCalledWith("pointermove", expect.any(Function), { passive: true });

    unmount();
    expect(removeSpy).toHaveBeenCalledWith("pointermove", expect.any(Function));
  });

  it("skips pointer tracking under prefers-reduced-motion: reduce", () => {
    mockMatchMedia({ reduced: true, touchOnly: false });
    const addSpy = vi.spyOn(window, "addEventListener");

    render(<EyeFollow size="md" />);
    const pointerCalls = addSpy.mock.calls.filter(([evt]) => evt === "pointermove");
    expect(pointerCalls).toHaveLength(0);
  });

  it("closes standalone eyes on password focus and reopens on blur on LoginPage and SignupPage", () => {
    const { unmount } = render(
      <ThemeProvider>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </ThemeProvider>
    );

    const loginPw = screen.getByLabelText("Password");
    const loginEyes = screen.getByTestId("eye-follow");
    expect(loginEyes).toHaveAttribute("data-eyes-closed", "false");

    fireEvent.focus(loginPw);
    expect(loginEyes).toHaveAttribute("data-eyes-closed", "true");

    fireEvent.blur(loginPw);
    expect(loginEyes).toHaveAttribute("data-eyes-closed", "false");
    unmount();

    render(
      <ThemeProvider>
        <MemoryRouter>
          <SignupPage />
        </MemoryRouter>
      </ThemeProvider>
    );

    const signupPw = screen.getByLabelText("Password");
    const signupEyes = screen.getByTestId("eye-follow");
    fireEvent.focus(signupPw);
    expect(signupEyes).toHaveAttribute("data-eyes-closed", "true");
    fireEvent.blur(signupPw);
    expect(signupEyes).toHaveAttribute("data-eyes-closed", "false");
  });
});
