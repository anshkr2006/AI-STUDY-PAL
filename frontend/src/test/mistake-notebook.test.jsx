import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as mistakesApi from "../api/mistakes";
import * as subjectsApi from "../api/subjects";
import { AnalyticsOverview } from "../components/dashboard/AnalyticsOverview";
import { MistakeNotebookSection } from "../components/mistakes/MistakeNotebookSection";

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

vi.mock("../api/subjects", () => ({
  listSubjects: vi.fn(),
}));

vi.mock("../api/mistakes", () => ({
  listMistakes: vi.fn(),
  getMistakeSummary: vi.fn(),
  getMistakeDetail: vi.fn(),
  startMistakeRetry: vi.fn(),
  startBatchMistakeRetry: vi.fn(),
  submitMistakeRetry: vi.fn(),
  reopenMistake: vi.fn(),
  addMistakeToFlashcards: vi.fn(),
}));

const BASE_SUMMARY = {
  total_unique_mistakes: 12,
  total_occurrences: 15,
  unresolved_count: 9,
  improving_count: 2,
  resolved_count: 1,
  repeated_count: 3,
  top_missed_topic: {
    subject_id: 1,
    subject_name: "Digital Electronics",
    canonical_topic: "RAM - Static and Dynamic",
    unresolved_count: 4,
    total_occurrences: 6,
  },
};

const SAMPLE_MISTAKE = {
  id: 101,
  subject_id: 1,
  subject_name: "Digital Electronics",
  canonical_topic: "RAM - Static and Dynamic",
  question_text: "Which RAM requires periodic refresh cycles?",
  options: ["SRAM", "DRAM", "ROM", "EPROM"],
  correct_index: 1,
  correct_answer_text: "DRAM",
  explanation: "DRAM uses leaking capacitors.",
  source_reference: { document_title: "DECA Notes", page_number: 2 },
  last_selected_index: 0,
  last_selected_text: "SRAM",
  mistake_count: 2,
  is_repeated: true,
  consecutive_correct_retries: 0,
  status: "unresolved",
  linked_revision_card_id: null,
  last_incorrect_at: "2026-12-21T10:00:00+00:00",
};

const RESOLVED_MISTAKE = {
  ...SAMPLE_MISTAKE,
  id: 102,
  question_text: "Which code differs by one bit between adjacent values?",
  canonical_topic: "Gray Code",
  correct_answer_text: "Gray Code",
  last_selected_index: null,
  last_selected_text: null,
  mistake_count: 1,
  is_repeated: false,
  consecutive_correct_retries: 2,
  status: "resolved",
};

describe("MistakeNotebookSection", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    subjectsApi.listSubjects.mockResolvedValue({
      subjects: [
        { id: 1, name: "Digital Electronics" },
        { id: 2, name: "Database Systems" },
      ],
    });
  });

  it("renders empty state when no mistakes exist", async () => {
    mistakesApi.listMistakes.mockResolvedValue({
      mistakes: [],
      total: 0,
      page: 1,
      per_page: 10,
      topics: [],
      summary: {
        total_unique_mistakes: 0,
        total_occurrences: 0,
        unresolved_count: 0,
        improving_count: 0,
        resolved_count: 0,
        repeated_count: 0,
      },
    });
    render(
      <MemoryRouter>
        <MistakeNotebookSection />
      </MemoryRouter>
    );
    expect(await screen.findByText("Your mistake notebook is empty.")).toBeVisible();
  });

  it("renders populated records, summary metrics, skipped badge, filters, and pagination", async () => {
    mistakesApi.listMistakes.mockResolvedValue({
      mistakes: [SAMPLE_MISTAKE, RESOLVED_MISTAKE],
      total: 12,
      page: 1,
      per_page: 10,
      topics: ["Gray Code", "RAM - Static and Dynamic"],
      summary: BASE_SUMMARY,
    });
    render(
      <MemoryRouter>
        <MistakeNotebookSection />
      </MemoryRouter>
    );
    expect(await screen.findByText("Which RAM requires periodic refresh cycles?")).toBeVisible();
    expect(screen.getByText("12")).toBeVisible();
    expect(screen.getByText("Skipped")).toBeVisible();
    expect(screen.getByText("Incorrect")).toBeVisible();
    expect(screen.getByText("Page 1 of 2")).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: /Next/i }));
    await waitFor(() => {
      expect(mistakesApi.listMistakes).toHaveBeenCalledWith(expect.objectContaining({ page: 2 }));
    });

    fireEvent.change(screen.getByLabelText("Filter mistakes by topic"), {
      target: { value: "Gray Code" },
    });
    await waitFor(() => {
      expect(mistakesApi.listMistakes).toHaveBeenCalledWith(
        expect.objectContaining({ topic: "Gray Code", page: 1 })
      );
    });
  });

  it("supports batch retry session, disabled submit guard, and end-of-session summary", async () => {
    mistakesApi.listMistakes.mockResolvedValue({
      mistakes: [SAMPLE_MISTAKE],
      total: 1,
      page: 1,
      per_page: 10,
      topics: ["RAM - Static and Dynamic"],
      summary: BASE_SUMMARY,
    });
    mistakesApi.startBatchMistakeRetry.mockResolvedValue({
      sessions: [
        {
          session_id: "sess-1",
          mistake_id: 101,
          subject_name: "Digital Electronics",
          canonical_topic: "RAM - Static and Dynamic",
          question_text: SAMPLE_MISTAKE.question_text,
          options: ["ROM", "DRAM", "SRAM", "EPROM"],
        },
        {
          session_id: "sess-2",
          mistake_id: 103,
          subject_name: "Database Systems",
          canonical_topic: "Normalization",
          question_text: "Which normal form removes transitive dependencies?",
          options: ["1NF", "2NF", "3NF", "UNF"],
        },
      ],
      total_queued: 2,
    });
    mistakesApi.submitMistakeRetry
      .mockResolvedValueOnce({
        result: {
          session_id: "sess-1",
          is_correct: true,
          selected_slot: 1,
          correct_slot: 1,
          correct_answer_text: "DRAM",
          explanation: "DRAM uses leaking capacitors.",
          mistake: { ...SAMPLE_MISTAKE, status: "improving", consecutive_correct_retries: 1 },
        },
        summary: { ...BASE_SUMMARY, unresolved_count: 8, improving_count: 3 },
      })
      .mockResolvedValueOnce({
        result: {
          session_id: "sess-2",
          is_correct: false,
          selected_slot: 0,
          correct_slot: 2,
          correct_answer_text: "3NF",
          explanation: "3NF eliminates transitive dependencies.",
          mistake: { ...SAMPLE_MISTAKE, id: 103, status: "unresolved", question_text: "Which normal form removes transitive dependencies?" },
        },
        summary: { ...BASE_SUMMARY, unresolved_count: 8, improving_count: 3 },
      });

    render(
      <MemoryRouter>
        <MistakeNotebookSection />
      </MemoryRouter>
    );
    fireEvent.click(await screen.findByRole("button", { name: /Retry Mistakes/i }));
    expect(await screen.findByText(/Batch Retry · Question 1 of 2/i)).toBeVisible();

    const submitBtn = screen.getByRole("button", { name: /Submit Retry/i });
    expect(submitBtn).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "DRAM" }));
    fireEvent.click(submitBtn);
    expect(await screen.findByText(/Status updated to Improving/i)).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: /Next Question/i }));
    fireEvent.click(await screen.findByRole("button", { name: "1NF" }));
    fireEvent.click(screen.getByRole("button", { name: /Submit Retry/i }));
    expect(await screen.findByText(/Status reopened as Unresolved/i)).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: /Finish & View Summary/i }));
    expect(await screen.findByText("You answered 1 of 2 correctly")).toBeVisible();
  });

  it("handles flashcard conversion, reopen, and error recovery", async () => {
    mistakesApi.listMistakes.mockResolvedValue({
      mistakes: [RESOLVED_MISTAKE],
      total: 1,
      page: 1,
      per_page: 10,
      topics: ["Gray Code"],
      summary: { ...BASE_SUMMARY, total_unique_mistakes: 1, resolved_count: 1, unresolved_count: 0, improving_count: 0 },
    });
    mistakesApi.getMistakeDetail.mockResolvedValue({ mistake: { ...RESOLVED_MISTAKE, occurrences: [] } });
    mistakesApi.addMistakeToFlashcards.mockResolvedValue({
      card: { id: 55 },
      created: true,
      message: "Added to Smart Revision.",
    });
    mistakesApi.reopenMistake.mockResolvedValue({
      mistake: { ...RESOLVED_MISTAKE, status: "unresolved", consecutive_correct_retries: 0, occurrences: [] },
      summary: { ...BASE_SUMMARY, total_unique_mistakes: 1, resolved_count: 0, unresolved_count: 1, improving_count: 0 },
    });

    render(
      <MemoryRouter>
        <MistakeNotebookSection />
      </MemoryRouter>
    );
    fireEvent.click(await screen.findByRole("button", { name: /Details/i }));
    fireEvent.click(await screen.findByRole("button", { name: /Add to Smart Revision/i }));
    expect(await screen.findByText("Added to Smart Revision.")).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: /Reopen/i }));
    expect(await screen.findByText("Mistake reopened for additional practice.")).toBeVisible();
  });

  it("displays real error state when listMistakes fails", async () => {
    mistakesApi.listMistakes.mockRejectedValue(new Error("Network offline"));
    render(
      <MemoryRouter>
        <MistakeNotebookSection />
      </MemoryRouter>
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("Network offline");
  });

  it("renders Mistake Notebook summary card on AnalyticsOverview", () => {
    render(
      <MemoryRouter>
        <AnalyticsOverview
          user={{ name: "Aarav Sharma" }}
          data={{
            totals: { subjects: 2, documents: 1, quizzes_completed: 2, vivas_total: 0 },
            syllabus_coverage_avg: 65,
            subject_progress: [],
            quiz_trends: [],
            weak_concepts: [],
            strong_concepts: [],
            plan_completion: { completed_tasks: 0, total_tasks: 0, percent: null },
            revision_summary: { total_cards: 1, due_today: 0, total_reviews: 0 },
            mistake_summary: BASE_SUMMARY,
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
    expect(screen.getByText(/9 unresolved · 3 repeated/i)).toBeVisible();
    expect(screen.getByRole("button", { name: /Open Mistake Notebook/i })).toBeVisible();
  });
});
