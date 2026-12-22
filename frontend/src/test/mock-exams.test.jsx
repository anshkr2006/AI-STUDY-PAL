import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as mockApi from "../api/mockExams";
import * as subjectsApi from "../api/subjects";
import { MockExamsSection } from "../components/exam/MockExamsSection";

vi.mock("../api/subjects", () => ({
  listSubjects: vi.fn(),
}));

vi.mock("../api/mockExams", () => ({
  listMockExams: vi.fn(),
  getMockExamPattern: vi.fn(),
  previewMockExam: vi.fn(),
  startMockExam: vi.fn(),
  getMockExamAttempt: vi.fn(),
  saveMockExamResponse: vi.fn(),
  submitMockExamAttempt: vi.fn(),
  abandonMockExamAttempt: vi.fn(),
}));

describe("MockExamsSection", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.sessionStorage.clear();
    subjectsApi.listSubjects.mockResolvedValue({ subjects: [{ id: 1, name: "Digital Electronics" }] });
    mockApi.listMockExams.mockResolvedValue({ exams: [], active_attempt: null });
    mockApi.getMockExamPattern.mockResolvedValue({ pattern: { has_evidence: false, note: "No PYQs analyzed yet." } });
  });

  it("renders creation screen, mode cards, labeled inputs, and empty state", async () => {
    render(<MemoryRouter><MockExamsSection /></MemoryRouter>);
    expect(await screen.findByText("No mock exams yet")).toBeVisible();
    expect(screen.getByText("Full Syllabus")).toBeVisible();
    expect(screen.getByText("University Pattern")).toBeVisible();
    expect(screen.getByText("Weakness Based")).toBeVisible();
    expect(screen.getByText("Survival Mock")).toBeVisible();
    expect(screen.getByText("Custom Exam")).toBeVisible();
    expect(screen.getByLabelText("Duration (minutes)")).toBeVisible();
  });

  it("starts active exam, displays timer & palette, saves response, marks review, and submits to results", async () => {
    const expires = new Date(Date.now() + 1800 * 1000).toISOString();
    const activePayload = {
      attempt: { id: "att-1", status: "in_progress", started_at: new Date().toISOString(), expires_at: expires, server_time: new Date().toISOString() },
      exam: { id: "ex-1", title: "DECA Mock", subject_id: 1, total_marks: 2, duration_minutes: 30 },
      questions: [
        {
          id: 10, section_name: "Section A — MCQs", order_index: 1, question_type: "mcq",
          canonical_topic: "RAM", marks: 2, question_text: "Which memory requires periodic refreshing?",
          options: ["SRAM", "DRAM", "ROM", "Flash"],
          response: { question_id: 10, selected_index: null, marked_for_review: false, revision_seq: 0 },
        },
      ],
    };
    const submittedPayload = {
      attempt: {
        id: "att-1", status: "submitted", started_at: activePayload.attempt.started_at, expires_at: expires,
        result_summary: {
          total_earned_marks: 2, maximum_marks: 2, marks_percent: 100, negative_marks_deducted: 0,
          total_questions: 1, attempted_questions: 1, mcq_correct: 1, mcq_attempted: 1, objective_accuracy_percent: 100,
          estimated_descriptive_marks: 0, descriptive_max_marks: 0, pending_review_marks: 0,
          formula: "Final = max(0, MCQ_correct*marks - MCQ_wrong*penalty + est_descriptive)",
        },
      },
      exam: activePayload.exam,
      questions: [{ ...activePayload.questions[0], correct_index: 1, response: { question_id: 10, selected_index: 1, awarded_marks: 2 } }],
    };

    mockApi.startMockExam.mockResolvedValue(activePayload);
    mockApi.saveMockExamResponse.mockResolvedValue({ response: { selected_index: 1, revision_seq: 1 }, accepted: true });
    mockApi.submitMockExamAttempt.mockResolvedValue(submittedPayload);

    render(<MemoryRouter><MockExamsSection /></MemoryRouter>);
    await screen.findByLabelText("Duration (minutes)");

    fireEvent.click(screen.getByRole("button", { name: /Start Examination/i }));
    expect(await screen.findByText(/Which memory requires periodic refreshing\?/i)).toBeVisible();

    fireEvent.click(screen.getByRole("radio", { name: /DRAM/i }));
    await waitFor(() => expect(mockApi.saveMockExamResponse).toHaveBeenCalledTimes(1));

    fireEvent.click(screen.getByRole("button", { name: /Mark for Review/i }));
    await waitFor(() => expect(mockApi.saveMockExamResponse).toHaveBeenCalledTimes(2));

    fireEvent.click(screen.getByRole("button", { name: /Submit Examination/i }));
    fireEvent.click(await screen.findByRole("button", { name: /Confirm Submit/i }));
    expect(await screen.findByText("2 / 2")).toBeVisible();
    expect(screen.getByText("100%")).toBeVisible();
  });
});
