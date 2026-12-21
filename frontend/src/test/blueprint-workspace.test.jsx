import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthLayout } from "../components/AuthLayout";
import {
  BlueprintEmptyState,
  BlueprintPageHeader,
  BlueprintProgress,
  BlueprintStat,
} from "../components/blueprint/BlueprintPrimitives";
import { ThemeProvider } from "../context/ThemeContext";

vi.mock("framer-motion", () => ({
  useReducedMotion: () => true,
  m: {
    div: ({ children, className, style }) => (
      <div className={className} style={style}>
        {children}
      </div>
    ),
    span: ({ children, className, style }) => (
      <span className={className} style={style}>
        {children}
      </span>
    ),
    svg: ({ children, className }) => <svg className={className}>{children}</svg>,
  },
}));

describe("Blueprint workspace primitives & auth layout", () => {
  it("renders BlueprintPageHeader, BlueprintStat, BlueprintProgress, and BlueprintEmptyState", () => {
    const onAction = vi.fn();
    render(
      <div>
        <BlueprintPageHeader
          eyebrow="Analysis"
          title="Syllabus Analyzer"
          description="Compare syllabus units against lecture notes."
        />
        <BlueprintStat label="Coverage" value="78.5%" sublabel="4 units tracked" tone="primary" />
        <BlueprintProgress value={78.5} label="Syllabus coverage" />
        <BlueprintEmptyState
          title="No materials yet"
          description="Upload a PDF to begin."
          actionLabel="Upload PDF"
          onAction={onAction}
        />
      </div>
    );

    expect(screen.getByRole("heading", { name: "Syllabus Analyzer" })).toBeVisible();
    expect(screen.getByText("78.5%")).toBeVisible();
    expect(screen.getByRole("progressbar", { name: "Syllabus coverage" })).toHaveAttribute(
      "aria-valuenow",
      "79"
    );
    expect(screen.getByRole("button", { name: "Upload PDF" })).toBeVisible();
  });

  it("renders login and signup Blueprint AuthLayout variants", () => {
    const { rerender } = render(
      <ThemeProvider>
        <MemoryRouter>
          <AuthLayout variant="login" title="Sign in to your account">
            <div>Login form slot</div>
          </AuthLayout>
        </MemoryRouter>
      </ThemeProvider>
    );

    expect(screen.getByRole("heading", { name: "Sign in to your account" })).toBeVisible();
    expect(screen.getByRole("heading", { name: /Pick up where/i })).toBeVisible();
    expect(screen.getByText("Login form slot")).toBeVisible();

    rerender(
      <ThemeProvider>
        <MemoryRouter>
          <AuthLayout variant="signup" title="Create your student account">
            <div>Signup form slot</div>
          </AuthLayout>
        </MemoryRouter>
      </ThemeProvider>
    );

    expect(screen.getByRole("heading", { name: "Create your student account" })).toBeVisible();
    expect(screen.getByRole("heading", { name: /Make a/i })).toBeVisible();
    expect(screen.getByText("Signup form slot")).toBeVisible();
  });
});
