import { render, screen } from "@testing-library/react";
import { LazyMotion, MotionConfig, domMax } from "framer-motion";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { CornerSwingTransition } from "../components/blueprint/CornerSwingTransition";

function renderWithMotion(ui, reducedMotion = "never") {
  return render(
    <LazyMotion features={domMax}>
      <MotionConfig reducedMotion={reducedMotion}>{ui}</MotionConfig>
    </LazyMotion>
  );
}

describe("CornerSwingTransition", () => {
  let startViewTransitionMock;
  let skipMock;

  beforeEach(() => {
    skipMock = vi.fn();
    startViewTransitionMock = vi.fn((cb) => {
      cb();
      return {
        finished: Promise.resolve(),
        skipTransition: skipMock,
      };
    });
    document.startViewTransition = startViewTransitionMock;
    document.body.dataset.mockExamActive = "0";
    document.documentElement.classList.remove("dashboard-swing-active");
  });

  afterEach(() => {
    delete document.startViewTransition;
    delete document.body.dataset.mockExamActive;
    document.documentElement.classList.remove("dashboard-swing-active");
  });

  it("does not trigger View Transition on initial mount or same-route re-render", () => {
    const { rerender } = renderWithMotion(
      <CornerSwingTransition routeKey="overview">
        {(k) => <div>Section {k}</div>}
      </CornerSwingTransition>
    );
    expect(screen.getByText("Section overview")).toBeInTheDocument();
    expect(startViewTransitionMock).not.toHaveBeenCalled();

    rerender(
      <LazyMotion features={domMax}>
        <MotionConfig reducedMotion="never">
          <CornerSwingTransition routeKey="overview">
            {(k) => <div>Section {k}</div>}
          </CornerSwingTransition>
        </MotionConfig>
      </LazyMotion>
    );
    expect(startViewTransitionMock).not.toHaveBeenCalled();
  });

  it("triggers scoped View Transition on routeKey change and settles on final route", async () => {
    const { rerender } = renderWithMotion(
      <CornerSwingTransition routeKey="overview">
        {(k) => <div>Section {k}</div>}
      </CornerSwingTransition>
    );

    rerender(
      <LazyMotion features={domMax}>
        <MotionConfig reducedMotion="never">
          <CornerSwingTransition routeKey="materials">
            {(k) => <div>Section {k}</div>}
          </CornerSwingTransition>
        </MotionConfig>
      </LazyMotion>
    );

    await Promise.resolve();
    expect(startViewTransitionMock).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Section materials")).toBeInTheDocument();
  });

  it("bypasses View Transition during active mock exam or reduced motion", () => {
    document.body.dataset.mockExamActive = "1";
    const { rerender } = renderWithMotion(
      <CornerSwingTransition routeKey="mock-exams">
        {(k) => <div>Section {k}</div>}
      </CornerSwingTransition>
    );
    rerender(
      <LazyMotion features={domMax}>
        <MotionConfig reducedMotion="never">
          <CornerSwingTransition routeKey="overview">
            {(k) => <div>Section {k}</div>}
          </CornerSwingTransition>
        </MotionConfig>
      </LazyMotion>
    );
    expect(startViewTransitionMock).not.toHaveBeenCalled();
    expect(screen.getByText("Section overview")).toBeInTheDocument();

    document.body.dataset.mockExamActive = "0";
    const r2 = renderWithMotion(
      <CornerSwingTransition routeKey="overview">
        {(k) => <div>Reduced {k}</div>}
      </CornerSwingTransition>,
      "always"
    );
    r2.rerender(
      <LazyMotion features={domMax}>
        <MotionConfig reducedMotion="always">
          <CornerSwingTransition routeKey="quizzes">
            {(k) => <div>Reduced {k}</div>}
          </CornerSwingTransition>
        </MotionConfig>
      </LazyMotion>
    );
    expect(startViewTransitionMock).not.toHaveBeenCalled();
    expect(screen.getByText("Reduced quizzes")).toBeInTheDocument();
  });
});
