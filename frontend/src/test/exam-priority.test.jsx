import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as examApi from "../api/examPriority";
import * as subjectsApi from "../api/subjects";
import { AnalyticsOverview } from "../components/dashboard/AnalyticsOverview";
import { ExamPrioritiesSection } from "../components/exam/ExamPrioritiesSection";

vi.mock("framer-motion", () => ({
  useReducedMotion: () => true,
  m: {
    div: ({ children, className, style }) => <div className={className} style={style}>{children}</div>,
    span: ({ children, className, style }) => <span className={className} style={style}>{children}</span>,
    button: ({ children, className, type = "button", onClick, disabled }) => (
      <button type={type} className={className} onClick={onClick} disabled={disabled}>{children}</button>
    ),
  },
}));

vi.mock("../api/planner", () => ({
  listPlans: vi.fn().mockResolvedValue({ plans: [] }),
  updatePlanTaskStatus: vi.fn().mockResolvedValue({}),
}));

vi.mock("../api/subjects", () => ({
  listSubjects: vi.fn(),
}));

vi.mock("../api/examPriority", () => ({
  getExamPriorityOverview: vi.fn(),
  getExamPriorityTopics: vi.fn(),
  previewExamStudyPlan: vi.fn(),
}));

const SAMPLE_TOPIC = {
  subject_id: 1,
  subject_name: "Digital Electronics",
  canonical_topic: "RAM - Static and Dynamic",
  unit_name: "Unit 2",
  priority_score: 0.78,
  priority_tier: "critical",
  mastery_status: "weak",
  evidence_status: "reliable_evidence",
  coverage_score: 0.3,
  estimated_minutes: 90,
  estimated_duration_label: "~90 min (est.)",
  reasons: [
    "Appeared in 3 of 4 analyzed PYQ papers (~18.0 historical marks allocated).",
    "Independent accuracy is 40.0% across 5 questions.",
  ],
  pyq_evidence: {
    total_analyzed_papers: 4,
    distinct_papers_count: 3,
    historical_marks: 18,
    sources: [{ document_title: "DECA 2024", year: 2024, page_number: 1, marks: 6 }],
  },
  score_breakdown: { pyq_importance: 0.74, learning_gap: 0.8, preparation_gap: 0.38, staleness: 0.2 },
  recommended_action: { label: "Review mistakes", route: "/dashboard/mistakes" },
};

describe("ExamPrioritiesSection", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    subjectsApi.listSubjects.mockResolvedValue({ subjects: [{ id: 1, name: "Digital Electronics" }] });
  });

  it("renders empty state cleanly", async () => {
    examApi.getExamPriorityTopics.mockResolvedValue({
      topics: [],
      summary: { total_topics: 0, critical_count: 0, high_count: 0, needs_practice_count: 0, revision_ready_count: 0, estimated_total_hours: 0 },
      exam_context: { days_remaining: null, available_hours: null, effective_survival_mode: false },
    });
    render(<MemoryRouter><ExamPrioritiesSection /></MemoryRouter>);
    expect(await screen.findByText("No exam priority data yet")).toBeVisible();
  });

  it("renders ranked critical topic, Survival Mode banner, expandable evidence, and read-only preview", async () => {
    examApi.getExamPriorityTopics.mockResolvedValue({
      topics: [SAMPLE_TOPIC],
      summary: { total_topics: 1, critical_count: 1, high_count: 0, needs_practice_count: 1, revision_ready_count: 0, estimated_total_hours: 1.5 },
      exam_context: { exam_date: "2026-12-26", days_remaining: 5, available_hours: 12, effective_survival_mode: true },
    });
    examApi.previewExamStudyPlan.mockResolvedValue({
      preview: {
        budget_hours: 12,
        allocated_hours: 1.5,
        unallocated_hours: 10.5,
        groups: { study_first: [SAMPLE_TOPIC], practise_next: [], quick_revision: [], remaining_topics: [] },
        capacity_warning: null,
        persisted: false,
      },
    });

    render(<MemoryRouter><ExamPrioritiesSection /></MemoryRouter>);
    expect(await screen.findByText("RAM - Static and Dynamic")).toBeVisible();
    expect(screen.getByText(/Survival Mode is active automatically/i)).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: /Why this priority\?/i }));
    expect(await screen.findByText("PYQ Evidence Sources")).toBeVisible();
    expect(screen.getByText(/DECA 2024/i)).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: /Preview Study Plan/i }));
    await waitFor(() => {
      expect(screen.getByText(/Read-Only Study Plan Preview/i)).toBeVisible();
    });
  });

  it("renders Your Exam Priorities card on AnalyticsOverview", () => {
    render(
      <MemoryRouter>
        <AnalyticsOverview
          user={{ name: "Aarav Sharma" }}
          data={{
            totals: { subjects: 1, documents: 1, quizzes_completed: 1, vivas_total: 0 },
            syllabus_coverage_avg: 30,
            subject_progress: [],
            quiz_trends: [],
            weak_concepts: [],
            strong_concepts: [],
            plan_completion: { completed_tasks: 0, total_tasks: 0, percent: null },
            revision_summary: { total_cards: 0, due_today: 0, total_reviews: 0 },
            exam_priority_summary: {
              total_topics: 4,
              critical_count: 2,
              estimated_total_hours: 4.5,
              days_remaining: 5,
              top_topic: "RAM - Static and Dynamic",
            },
            upcoming_exams: [],
            recommended_next_task: null,
            recent_activity: [],
          }}
          isLoading={false}
          error=""
          onRefresh={() => {}}
        />
      </MemoryRouter>
    );
    expect(screen.getByText("Your Exam Priorities")).toBeVisible();
    expect(screen.getByText(/Exam in 5 days · 2 critical topics/i)).toBeVisible();
  });
});
