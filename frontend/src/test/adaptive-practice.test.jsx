import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as adaptiveApi from "../api/adaptive";
import * as subjectsApi from "../api/subjects";
import { AdaptivePracticeSection } from "../components/adaptive/AdaptivePracticeSection";
import { AnalyticsOverview } from "../components/dashboard/AnalyticsOverview";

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

vi.mock("../api/adaptive", () => ({
  getAdaptiveRecommendations: vi.fn(),
  getAdaptiveProfiles: vi.fn(),
  previewAdaptiveSession: vi.fn(),
  startAdaptiveSession: vi.fn(),
  listAdaptiveSessions: vi.fn(),
  getAdaptiveSession: vi.fn(),
  submitAdaptiveAnswer: vi.fn(),
  abandonAdaptiveSession: vi.fn(),
}));

const SAMPLE_REC = {
  subject_id: 1,
  subject_name: "Digital Electronics",
  canonical_topic: "RAM - Static and Dynamic",
  mastery_status: "weak",
  evidence_status: "reliable_evidence",
  priority_score: 0.72,
  recommended_difficulty: "easy",
  recommended_mode: "foundational",
  primary_reason: "You have 2 repeated unresolved mistake(s) on this topic.",
  available_bank_questions: 4,
};

describe("AdaptivePracticeSection", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.sessionStorage.clear();
    subjectsApi.listSubjects.mockResolvedValue({ subjects: [{ id: 1, name: "Digital Electronics" }] });
  });

  it("renders empty state when no bank questions are available", async () => {
    adaptiveApi.getAdaptiveRecommendations.mockResolvedValue({
      recommendations: [],
      active_session: null,
    });
    render(
      <MemoryRouter>
        <AdaptivePracticeSection />
      </MemoryRouter>
    );
    expect(await screen.findByText("Ready to build your adaptive practice")).toBeVisible();
  });

  it("renders recommendations and runs a full adaptive session to summary", async () => {
    adaptiveApi.getAdaptiveRecommendations.mockResolvedValue({
      recommendations: [SAMPLE_REC],
      active_session: null,
    });
    adaptiveApi.startAdaptiveSession.mockResolvedValue({
      session: {
        id: "adp-1",
        subject_id: 1,
        subject_name: "Digital Electronics",
        actual_count: 1,
        answered_count: 0,
        correct_count: 0,
        newly_recorded_mistakes: 0,
        score_percent: 0,
        status: "in_progress",
        topic_breakdown: [],
        items: [
          {
            id: 11,
            order_index: 0,
            subject_name: "Digital Electronics",
            canonical_topic: "RAM - Static and Dynamic",
            question_text: "Why does DRAM need periodic refresh?",
            options: ["Magnetic decay", "Leaking capacitors", "ROM lock", "Static latch"],
            difficulty: "medium",
            selection_reason: "Concept transfer check",
            is_concept_transfer: true,
            is_identical_retry: false,
            answered: false,
          },
        ],
      },
    });
    adaptiveApi.submitAdaptiveAnswer.mockResolvedValue({
      result: {
        item: {
          id: 11,
          order_index: 0,
          subject_name: "Digital Electronics",
          canonical_topic: "RAM - Static and Dynamic",
          question_text: "Why does DRAM need periodic refresh?",
          options: ["Magnetic decay", "Leaking capacitors", "ROM lock", "Static latch"],
          difficulty: "medium",
          selected_index: 1,
          correct_index: 1,
          correct_answer_text: "Leaking capacitors",
          is_correct: true,
          explanation: "DRAM stores charge inside leaking capacitors.",
          answered: true,
        },
        saved_to_mistake_notebook: false,
        session: {
          id: "adp-1",
          actual_count: 1,
          answered_count: 1,
          correct_count: 1,
          newly_recorded_mistakes: 0,
          score_percent: 100,
          status: "completed",
          topic_breakdown: [
            {
              canonical_topic: "RAM - Static and Dynamic",
              subject_name: "Digital Electronics",
              answered: 1,
              correct: 1,
              accuracy_percent: 100,
              concept_transfer_count: 1,
            },
          ],
        },
      },
    });

    render(
      <MemoryRouter>
        <AdaptivePracticeSection />
      </MemoryRouter>
    );
    expect((await screen.findAllByText("RAM - Static and Dynamic")).length).toBeGreaterThanOrEqual(1);
    fireEvent.click(screen.getAllByRole("button", { name: /Start Adaptive Session/i })[0]);

    expect(await screen.findByText("Why does DRAM need periodic refresh?")).toBeVisible();
    expect(screen.getByText("Concept Transfer Question")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Leaking capacitors" }));
    fireEvent.click(screen.getByRole("button", { name: /Submit Answer/i }));

    await waitFor(() => {
      expect(screen.getByText("Score: 1/1 (100%)")).toBeVisible();
    });
  });

  it("renders Your Personalized Practice entry point on Dashboard", () => {
    render(
      <MemoryRouter>
        <AnalyticsOverview
          user={{ name: "Aarav Sharma" }}
          data={{
            totals: { subjects: 1, documents: 0, quizzes_completed: 1, vivas_total: 0 },
            syllabus_coverage_avg: null,
            subject_progress: [],
            quiz_trends: [],
            weak_concepts: [],
            strong_concepts: [],
            plan_completion: { completed_tasks: 0, total_tasks: 0, percent: null },
            revision_summary: { total_cards: 0, due_today: 0, total_reviews: 0 },
            adaptive_summary: {
              has_active_session: false,
              has_available_questions: true,
              recommended_topics: [SAMPLE_REC],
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
    expect(screen.getByText("Your Personalized Practice")).toBeVisible();
    expect(screen.getByRole("button", { name: "Start Practice" })).toBeVisible();
  });
});
