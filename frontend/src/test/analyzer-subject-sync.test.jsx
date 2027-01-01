import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PyqAnalyzerSection } from "../components/pyq/PyqAnalyzerSection";
import { SyllabusAnalyzerSection } from "../components/syllabus/SyllabusAnalyzerSection";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    user: { id: 1, is_guest: false },
    guestStatus: null,
    refreshGuestStatus: vi.fn(),
  }),
}));

vi.mock("../api/subjects", () => ({
  listSubjects: vi.fn().mockResolvedValue({
    subjects: [
      { id: 1, name: "Computer Networks", subject_code: "CS403" },
      { id: 2, name: "Operating Systems", subject_code: "CS401" },
    ],
  }),
  createSubject: vi.fn(),
}));

vi.mock("../api/documents", () => ({
  listDocuments: vi.fn().mockResolvedValue({
    documents: [
      { id: 10, subject_id: 1, category: "syllabus", title: "CN_syllabus", page_count: 1 },
      { id: 11, subject_id: 1, category: "notes", title: "CN_notes", page_count: 1 },
      { id: 12, subject_id: 1, category: "pyq", title: "CN_pyq", page_count: 1 },
      { id: 20, subject_id: 2, category: "syllabus", title: "OS_syllabus", page_count: 1 },
      { id: 21, subject_id: 2, category: "notes", title: "OS_notes", page_count: 1 },
      { id: 22, subject_id: 2, category: "pyq", title: "OS_pyq", page_count: 1 },
    ],
  }),
  uploadDocument: vi.fn(),
}));

vi.mock("../api/syllabus", () => ({
  extractSyllabusTopics: vi.fn(),
  runSyllabusAnalysis: vi.fn(),
  listSyllabusAnalyses: vi.fn().mockResolvedValue({
    analyses: [
      {
        id: 101,
        subject_id: 2,
        subject_name: "Operating Systems",
        syllabus_title: "OS_syllabus",
        overall_coverage: 50,
        total_topics: 4,
        created_at: "2027-01-01T00:00:00Z",
      },
    ],
  }),
  getSyllabusAnalysis: vi.fn().mockResolvedValue({
    analysis: {
      id: 101,
      subject_id: 2,
      subject_name: "Operating Systems",
      syllabus_title: "OS_syllabus",
      overall_coverage: 50,
      covered_count: 1,
      partial_count: 2,
      missing_count: 1,
      units: [{ unit_title: "Unit 1", unit_coverage: 50, topics: [] }],
    },
  }),
  deleteSyllabusAnalysis: vi.fn(),
}));

vi.mock("../api/pyq", () => ({
  listPyqAnalyses: vi.fn().mockResolvedValue({
    analyses: [
      {
        id: 201,
        subject_id: 2,
        subject_name: "Operating Systems",
        total_questions: 5,
        repeated_groups_count: 2,
        created_at: "2027-01-01T00:00:00Z",
      },
    ],
  }),
  getPyqAnalysis: vi.fn().mockResolvedValue({
    analysis: {
      id: 201,
      subject_id: 2,
      subject_name: "Operating Systems",
      total_questions: 5,
      repeated_groups_count: 2,
      analytics: {
        disclaimer: "Based on historical frequency.",
        topic_frequency: [],
        unit_distribution: [],
        repeated_groups: [],
      },
      questions: [],
    },
  }),
  runPyqAnalysis: vi.fn(),
  updatePyqQuestion: vi.fn(),
  deletePyqAnalysis: vi.fn(),
}));

describe("Phase 8O.21 — Analyzer Subject Synchronization", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("synchronizes Syllabus Analyzer subject selector when opening a saved report and clears stale report on subject change", async () => {
    render(
      <MemoryRouter>
        <SyllabusAnalyzerSection />
      </MemoryRouter>
    );

    const select = await screen.findByLabelText(/^Subject$/i);
    await waitFor(() => expect(select.value).toBe("1"));

    fireEvent.click(await screen.findByRole("button", { name: /Open Report/i }));

    await waitFor(() => expect(select.value).toBe("2"));
    expect(screen.getByText(/Weighted Coverage/i)).toBeInTheDocument();

    fireEvent.change(select, { target: { value: "1" } });
    await waitFor(() =>
      expect(screen.queryByText(/COVERAGE ANALYSIS REPORT/i)).not.toBeInTheDocument()
    );
  });

  it("synchronizes PYQ Analyzer subject selector when opening a saved report and clears stale report on subject change", async () => {
    render(
      <MemoryRouter>
        <PyqAnalyzerSection />
      </MemoryRouter>
    );

    const select = await screen.findByLabelText(/^Subject$/i);
    await waitFor(() => expect(select.value).toBe("1"));

    fireEvent.click(await screen.findByRole("button", { name: /^Open$/i }));

    await waitFor(() => expect(select.value).toBe("2"));
    expect(screen.getByText(/Historical Exam Analytics/i)).toBeInTheDocument();

    fireEvent.change(select, { target: { value: "1" } });
    await waitFor(() =>
      expect(screen.queryByText(/Historical Exam Analytics/i)).not.toBeInTheDocument()
    );
  });
});
