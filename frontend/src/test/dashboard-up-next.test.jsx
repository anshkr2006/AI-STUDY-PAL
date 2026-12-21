import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AnalyticsOverview } from "../components/dashboard/AnalyticsOverview";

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
    button: ({ children, className, type = "button", onClick, disabled }) => (
      <button type={type} className={className} onClick={onClick} disabled={disabled}>
        {children}
      </button>
    ),
  },
}));

vi.mock("../api/planner", () => ({
  listPlans: vi.fn().mockResolvedValue({ plans: [] }),
  updatePlanTaskStatus: vi.fn().mockResolvedValue({}),
}));

function makeOverview(overrides = {}) {
  return {
    totals: { subjects: 0, documents: 0, quizzes_completed: 0, vivas_total: 0 },
    syllabus_coverage_avg: null,
    subject_progress: [],
    quiz_trends: [],
    weak_concepts: [],
    strong_concepts: [],
    plan_completion: { completed_tasks: 0, total_tasks: 0, percent: null },
    revision_summary: { total_cards: 0, due_today: 0, total_reviews: 0 },
    upcoming_exams: [],
    recommended_next_task: null,
    recent_activity: [],
    ...overrides,
  };
}

describe("AnalyticsOverview UP NEXT & progress states", () => {
  it("guides empty accounts to create their first subject", () => {
    render(
      <MemoryRouter>
        <AnalyticsOverview user={{ name: "Aarav Sharma" }} data={makeOverview()} isLoading={false} error="" onRefresh={() => {}} />
      </MemoryRouter>
    );
    expect(screen.getByText(/Start by adding your first subject/i)).toBeVisible();
    expect(screen.getByRole("button", { name: /Create Subject/i })).toBeVisible();
    expect(screen.getByText(/Getting Started Checklist/i)).toBeVisible();
  });

  it("guides accounts with subjects but no materials to upload PDFs", () => {
    render(
      <MemoryRouter>
        <AnalyticsOverview
          user={{ name: "Aarav Sharma" }}
          data={makeOverview({ totals: { subjects: 1, documents: 0, quizzes_completed: 0, vivas_total: 0 } })}
          isLoading={false}
          error=""
          onRefresh={() => {}}
        />
      </MemoryRouter>
    );
    expect(screen.getByText(/Upload your syllabus and notes/i)).toBeVisible();
    expect(screen.getByRole("button", { name: /Upload Materials/i })).toBeVisible();
  });

  it("guides accounts with subjects and documents but no quizzes to analyze syllabus", () => {
    render(
      <MemoryRouter>
        <AnalyticsOverview
          user={{ name: "Aarav Sharma" }}
          data={makeOverview({ totals: { subjects: 1, documents: 4, quizzes_completed: 0, vivas_total: 0 } })}
          isLoading={false}
          error=""
          onRefresh={() => {}}
        />
      </MemoryRouter>
    );
    expect(screen.getByText(/Analyze your syllabus & start practice/i)).toBeVisible();
    expect(screen.getByRole("button", { name: /Open Syllabus Analyzer/i })).toBeVisible();
  });

  it("renders authoritative backend recommended_next_task and accessible SVG trend chart", () => {
    render(
      <MemoryRouter>
        <AnalyticsOverview
          user={{ name: "Aarav Sharma" }}
          data={makeOverview({
            totals: { subjects: 1, documents: 4, quizzes_completed: 2, vivas_total: 1 },
            recommended_next_task: {
              type: "revision",
              title: "Complete 3 due flashcard(s) in Smart Revision",
              route: "/dashboard/revision",
            },
            revision_summary: { total_cards: 5, due_today: 3, total_reviews: 2 },
            quiz_trends: [
              { id: 1, subject_name: "DECA", topic_name: "Gray Code", score_percent: 40 },
              { id: 2, subject_name: "DECA", topic_name: "RAM", score_percent: 85 },
            ],
          })}
          isLoading={false}
          error=""
          onRefresh={() => {}}
        />
      </MemoryRouter>
    );
    expect(screen.getByText(/Complete 3 due flashcard\(s\) in Smart Revision/i)).toBeVisible();
    expect(screen.getByRole("button", { name: /Start Revision/i })).toBeVisible();
    expect(screen.getByRole("img", { name: /Quiz accuracy trend across 2 attempts/i })).toBeVisible();
  });
});
