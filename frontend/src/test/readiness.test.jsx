import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { LazyMotion, MotionConfig, domMax } from "framer-motion";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AssessmentRing } from "../components/readiness/AssessmentRing";
import { LearningTrends } from "../components/readiness/LearningTrends";
import { MasteryBreakdown, computeSyllabusDistribution } from "../components/readiness/MasteryBreakdown";
import { MistakeRecovery } from "../components/readiness/MistakeRecovery";
import { MockPerformanceSummary } from "../components/readiness/MockPerformanceSummary";
import { ReadinessSection } from "../components/readiness/ReadinessSection";
import { ReadinessSummaryCard } from "../components/readiness/ReadinessSummaryCard";
import { RecommendedActionCard, isSafeInternalRoute } from "../components/readiness/RecommendedActionCard";
import { TopicOverview } from "../components/readiness/TopicOverview";
import * as readinessApi from "../api/readiness";
import * as subjectsApi from "../api/subjects";

vi.mock("../api/readiness", () => ({
  getReadinessOverview: vi.fn(),
}));

vi.mock("../api/subjects", () => ({
  listSubjects: vi.fn(),
}));

function LocationEcho() {
  const loc = useLocation();
  return <div data-testid="loc-echo">{`${loc.pathname}${loc.search}`}</div>;
}

function renderUi(ui, { initialEntry = "/dashboard/readiness", reducedMotion = "never" } = {}) {
  return render(
    <LazyMotion features={domMax}>
      <MotionConfig reducedMotion={reducedMotion}>
        <MemoryRouter initialEntries={[initialEntry]}>
          <Routes>
            <Route
              path="*"
              element={
                <>
                  {ui}
                  <LocationEcho />
                </>
              }
            />
          </Routes>
        </MemoryRouter>
      </MotionConfig>
    </LazyMotion>
  );
}

function make15TopicPayload(subjectId = 1, name = "Digital Electronics and Computer Architecture") {
  const topics = [
    ...Array.from({ length: 4 }, (_, i) => ({
      canonical_topic: i === 0 ? "RAM" : `StrongTopic${i}`,
      in_syllabus: true,
      mastery_status: "strong",
      mastery_supported_by_distinct_evidence: true,
      repeated_recovery_only: false,
      qualifying_questions: 4,
      answered_count: 4,
      correct_count: 4,
      incorrect_count: 0,
      accuracy_percent: 100.0,
      answered_accuracy_percent: 100.0,
      distinct_answered_question_count: 4,
      first_response_accuracy_percent: 100.0,
      repeated_answered_exposure_count: 0,
      evidence_sufficiency: "sufficient",
      unresolved_mistakes: 0,
      due_cards: 0,
      last_practice_at: "2026-12-20T10:00:00+00:00",
      stale_evidence: false,
    })),
    ...Array.from({ length: 3 }, (_, i) => ({
      canonical_topic: i === 0 ? "Flip-Flops" : `DevTopic${i}`,
      in_syllabus: true,
      mastery_status: "developing",
      mastery_supported_by_distinct_evidence: true,
      repeated_recovery_only: false,
      qualifying_questions: 2,
      answered_count: 2,
      correct_count: 2,
      incorrect_count: 0,
      accuracy_percent: 100.0,
      answered_accuracy_percent: 100.0,
      distinct_answered_question_count: 2,
      first_response_accuracy_percent: 100.0,
      repeated_answered_exposure_count: 0,
      evidence_sufficiency: "limited",
      unresolved_mistakes: 0,
      due_cards: 0,
      last_practice_at: "2026-12-20T10:00:00+00:00",
      stale_evidence: false,
    })),
    ...Array.from({ length: 2 }, (_, i) => ({
      canonical_topic: i === 0 ? "Gray Code" : `WeakTopic${i}`,
      in_syllabus: true,
      mastery_status: "weak",
      mastery_supported_by_distinct_evidence: true,
      repeated_recovery_only: false,
      qualifying_questions: 4,
      answered_count: 4,
      correct_count: 1,
      incorrect_count: 3,
      accuracy_percent: 25.0,
      answered_accuracy_percent: 25.0,
      distinct_answered_question_count: 4,
      first_response_accuracy_percent: 25.0,
      repeated_answered_exposure_count: 0,
      evidence_sufficiency: "sufficient",
      unresolved_mistakes: i === 0 ? 2 : 0,
      due_cards: 1,
      last_practice_at: "2026-12-20T10:00:00+00:00",
      stale_evidence: false,
    })),
    ...Array.from({ length: 6 }, (_, i) => ({
      canonical_topic: `UnassessedTopic${i}`,
      in_syllabus: true,
      mastery_status: "untested",
      mastery_supported_by_distinct_evidence: null,
      qualifying_questions: 0,
      answered_count: 0,
      correct_count: 0,
      incorrect_count: 0,
      accuracy_percent: null,
      answered_accuracy_percent: null,
      distinct_answered_question_count: 0,
      first_response_accuracy_percent: null,
      repeated_answered_exposure_count: 0,
      evidence_sufficiency: "none",
      unresolved_mistakes: 0,
      due_cards: 0,
      last_practice_at: null,
      stale_evidence: false,
    })),
    {
      canonical_topic: "OutOfSyllabusTopic",
      in_syllabus: false,
      mastery_status: "strong",
      mastery_supported_by_distinct_evidence: true,
      qualifying_questions: 3,
      answered_count: 3,
      correct_count: 3,
      incorrect_count: 0,
      accuracy_percent: 100.0,
      answered_accuracy_percent: 100.0,
      distinct_answered_question_count: 3,
      first_response_accuracy_percent: 100.0,
      repeated_answered_exposure_count: 0,
      evidence_sufficiency: "sufficient",
      unresolved_mistakes: 0,
      due_cards: 0,
      last_practice_at: null,
      stale_evidence: false,
    },
  ];

  return {
    subject: { id: subjectId, name, subject_code: "ECL255" },
    syllabus_coverage: { analyzed: true, total_topics: 15, covered_topics: 10, partial_topics: 3, missing_topics: 2, overall_percent: 80.0 },
    assessment_breadth: {
      total_syllabus_topics: 15,
      topics_with_exposure: 9,
      assessed_syllabus_topics: 9,
      unassessed_syllabus_topics: 6,
      sufficiently_assessed_topics: 6,
      limited_evidence_topics: 3,
      assessed_percent: 60.0,
      sufficiently_assessed_percent: 40.0,
    },
    practice_evidence: { qualifying_questions: 30, answered_count: 30, correct_count: 24, incorrect_count: 6, accuracy_percent: 80.0, answered_accuracy_percent: 80.0 },
    topic_mastery: { strong: 5, developing: 3, weak: 2, untested: 6, stale_topics_count: 0, topics },
    mistakes_summary: { total: 4, unresolved: 2, improving: 1, resolved: 1, repeated: 1 },
    revision_summary: { total_cards: 5, due_cards: 3, overdue_cards: 2, due_today_cards: 1 },
    mock_exams_summary: {
      finalized_attempts: 1,
      active_attempts: 0,
      latest_total_earned_marks: 2.47,
      latest_maximum_marks: 7.0,
      latest_marks_percent: 35.3,
      latest_attempt_rate_percent: 50.0,
      latest_objective_accuracy_percent: 0.0,
      latest_objective_wrong: 1,
      latest_blank_objective: 2,
      latest_negative_deducted: 0.25,
      latest_estimated_descriptive_marks: 2.72,
      latest_descriptive_max_marks: 4.0,
      pending_descriptive_reviews: 1,
    },
    learning_insights: [
      { id: "unresolved_mistakes", severity: "attention", title: "Unresolved mistakes", message: "2 unresolved mistakes remain." },
    ],
    learning_trends: {
      overall_status: "improving",
      topic_trends: [
        { canonical_topic: "RAM", difficulty: "medium", status: "improving", earlier_correct: 1, earlier_total: 3, earlier_percent: 33.3, recent_correct: 3, recent_total: 3, recent_percent: 100.0, delta_percent: 66.7, date_range: { start: "2026-12-10T10:00:00Z", end: "2026-12-12T10:00:00Z" } },
      ],
      heuristic_note: "Heuristic note",
    },
    recommended_action: {
      type: "review_mistakes",
      label: "Review mistakes",
      reason: "2 unresolved mistakes",
      subject_id: subjectId,
      topic: "Gray Code",
      route: `/dashboard/mistakes?subject_id=${subjectId}&topic=Gray+Code`,
    },
  };
}

describe("Phase 8F.3 Exam Readiness Dashboard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders 9/15 ring (60%), reconciles syllabus mastery 4+3+2+6=15 excluding out-of-syllabus, and supports URL subject context", async () => {
    subjectsApi.listSubjects.mockResolvedValue({
      subjects: [
        { id: 1, name: "Operating Systems", subject_code: "CS302" },
        { id: 2, name: "Digital Electronics and Computer Architecture", subject_code: "ECL255" },
      ],
    });
    readinessApi.getReadinessOverview.mockResolvedValue(
      make15TopicPayload(2, "Digital Electronics and Computer Architecture")
    );

    renderUi(<ReadinessSection />, { initialEntry: "/dashboard/readiness?subject_id=2" });

    await waitFor(() => expect(screen.getByText("9 of 15")).toBeInTheDocument());
    expect(screen.getByRole("img", { name: /9 of 15 syllabus topics \(60% assessment breadth\)/i })).toBeInTheDocument();
    expect(screen.getByText("4 topics")).toBeInTheDocument();
    expect(screen.getByText("3 topics")).toBeInTheDocument();
    expect(screen.getByText("2 topics")).toBeInTheDocument();
    expect(screen.getByText("6 topics")).toBeInTheDocument();
    expect(screen.getByText("Topics (15)")).toBeInTheDocument();
    expect(screen.queryByText("OutOfSyllabusTopic")).not.toBeInTheDocument();
  });

  it("handles invalid URL subject_id without falling back to another subject, and supports no-subjects & error states", async () => {
    subjectsApi.listSubjects.mockResolvedValue({ subjects: [{ id: 1, name: "DBMS" }] });
    renderUi(<ReadinessSection />, { initialEntry: "/dashboard/readiness?subject_id=999" });

    await waitFor(() => expect(screen.getByText("Selected subject is unavailable")).toBeInTheDocument());
    expect(readinessApi.getReadinessOverview).not.toHaveBeenCalled();

    subjectsApi.listSubjects.mockResolvedValue({ subjects: [] });
    renderUi(<ReadinessSection />);
    await waitFor(() => expect(screen.getByText(/Go to My Subjects/i)).toBeInTheDocument());

    subjectsApi.listSubjects.mockRejectedValue(new Error("Network error"));
    renderUi(<ReadinessSection />);
    await waitFor(() => expect(screen.getByText("Network error")).toBeInTheDocument());
  });

  it("cancels stale subject responses when switching subjects rapidly", async () => {
    subjectsApi.listSubjects.mockResolvedValue({
      subjects: [
        { id: 1, name: "Subject A" },
        { id: 2, name: "Subject B" },
      ],
    });
    let resolveFirst;
    readinessApi.getReadinessOverview.mockImplementation((sid) => {
      if (String(sid) === "1") {
        return new Promise((r) => {
          resolveFirst = r;
        });
      }
      return Promise.resolve(make15TopicPayload(2, "Subject B"));
    });

    renderUi(<ReadinessSection />);
    await waitFor(() =>
      expect(readinessApi.getReadinessOverview).toHaveBeenCalledWith("1", expect.anything())
    );

    fireEvent.change(screen.getByLabelText("Subject"), { target: { value: "2" } });
    await waitFor(() => expect(screen.getByText("9 of 15")).toBeInTheDocument());

    // Resolve stale first request with different count -> must NOT overwrite Subject B
    const stalePayload = make15TopicPayload(1, "Subject A");
    stalePayload.assessment_breadth.assessed_syllabus_topics = 1;
    resolveFirst(stalePayload);
    await waitFor(() => expect(screen.getByText("9 of 15")).toBeInTheDocument());
  });

  it("renders no-syllabus ring, 1/20 breadth, repeated-only qualification, blank-only unassessed, and null accuracy", () => {
    renderUi(<AssessmentRing analyzed={false} total={0} assessed={0} percent={null} />, { reducedMotion: "always" });
    expect(screen.getByText("No syllabus data")).toBeInTheDocument();

    const repeatedOnlyTopic = {
      canonical_topic: "RepeatedMux",
      in_syllabus: true,
      mastery_status: "strong",
      mastery_supported_by_distinct_evidence: false,
      repeated_recovery_only: true,
      qualifying_questions: 5,
      answered_count: 5,
      correct_count: 5,
      incorrect_count: 0,
      accuracy_percent: 100.0,
      answered_accuracy_percent: 100.0,
      distinct_answered_question_count: 1,
      first_response_accuracy_percent: 100.0,
      repeated_answered_exposure_count: 4,
      evidence_sufficiency: "repeated_only",
      unresolved_mistakes: 0,
      due_cards: 0,
      last_practice_at: null,
    };
    const blankTopic = {
      canonical_topic: "BlankOnly",
      in_syllabus: true,
      mastery_status: "weak",
      answered_count: 0,
      correct_count: 0,
      incorrect_count: 0,
      accuracy_percent: 0.0,
      answered_accuracy_percent: null,
      distinct_answered_question_count: 0,
      first_response_accuracy_percent: null,
      repeated_answered_exposure_count: 0,
      evidence_sufficiency: "none",
      unresolved_mistakes: 0,
      due_cards: 0,
    };
    const dist = computeSyllabusDistribution([repeatedOnlyTopic, blankTopic]);
    expect(dist).toEqual({ strong: 0, developing: 1, weak: 0, unassessed: 1, total: 2, uncorroboratedStrong: 1 });

    const onFilter = vi.fn();
    renderUi(
      <>
        <MasteryBreakdown topics={[repeatedOnlyTopic, blankTopic]} totalSyllabusTopics={2} activeFilter="all" onSelectFilter={onFilter} />
        <TopicOverview topics={[repeatedOnlyTopic, blankTopic]} totalSyllabusTopics={2} statusFilter="all" onStatusFilterChange={onFilter} />
      </>
    );
    expect(screen.getByText("Developing (repeated-only)")).toBeInTheDocument();
    expect(screen.getAllByText("Unassessed").length).toBeGreaterThanOrEqual(2);

    fireEvent.click(screen.getByRole("button", { name: /RepeatedMux/i }));
    expect(screen.getByText(/You’ve answered this question several times/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Search topics"), { target: { value: "Blank" } });
    expect(screen.getByText("BlankOnly")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /BlankOnly/i }));
    expect(screen.getAllByText("Not enough data").length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText("No questions answered yet.").length).toBeGreaterThanOrEqual(1);
  });

  it("validates safe recommended action routes, rejects unsafe URLs, and renders trends/mistakes/mocks/summary card", () => {
    expect(isSafeInternalRoute("https://evil.example/phish")).toBe(false);
    expect(isSafeInternalRoute("//evil.example")).toBe(false);
    expect(isSafeInternalRoute("/dashboard/mistakes?subject_id=1")).toBe(true);

    const smallSampleTrends = {
      ...make15TopicPayload().learning_trends,
      topic_trends: [
        { ...make15TopicPayload().learning_trends.topic_trends[0], earlier_total: 2, earlier_percent: 50.0, delta_percent: 50.0 },
      ],
    };

    renderUi(
      <>
        <RecommendedActionCard action={{ label: "Evil", reason: "Bad", route: "https://evil.example" }} />
        <RecommendedActionCard action={{ label: "Review mistakes", reason: "2 unresolved mistakes", topic: "Gray Code", route: "/dashboard/mistakes?subject_id=1&topic=Gray+Code" }} />
        <LearningTrends trends={smallSampleTrends} />
        <MistakeRecovery subjectId={1} mistakes={make15TopicPayload().mistakes_summary} revision={make15TopicPayload().revision_summary} />
        <MockPerformanceSummary subjectId={1} mockSummary={make15TopicPayload().mock_exams_summary} />
        <ReadinessSummaryCard
          subjectProgress={[
            { id: 2, name: "OS", subject_code: "CS302", document_count: 0, syllabus_coverage: null, quiz_accuracy: null },
            { id: 1, name: "DECA", subject_code: "ECL255", document_count: 2, syllabus_coverage: 80.0, quiz_accuracy: 75.0 },
          ]}
        />
      </>
    );

    expect(screen.getByText("Destination route unavailable.")).toBeInTheDocument();
    expect(screen.getByText("+50 percentage points")).toBeInTheDocument();
    expect(screen.getByText(/Limited sample size/i)).toBeInTheDocument();
    expect(screen.getByText(/Descriptive \(Estimated offline\)/i)).toBeInTheDocument();
    expect(screen.getByText(/1 pending self-review/i)).toBeInTheDocument();
    expect(screen.getByText(/Total due now: 3 \(2 overdue \+ 1 due today\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Notes coverage: 80% · Quiz-only accuracy: 75%/i)).toBeInTheDocument();
    expect(screen.getByText(/Subject snapshot · \+1 more/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Review mistakes" }));
    expect(screen.getByTestId("loc-echo").textContent).toBe("/dashboard/mistakes?subject_id=1&topic=Gray+Code");

    fireEvent.click(screen.getByRole("button", { name: "View Exam Readiness" }));
    expect(screen.getByTestId("loc-echo").textContent).toBe("/dashboard/readiness?subject_id=1");
  });

  it("renders distinct empty states (no syllabus vs search vs status filter), contextual topic actions, and 0/5 & 15/15 rings", () => {
    const onFilter = vi.fn();
    renderUi(
      <>
        <AssessmentRing assessed={0} total={5} percent={0} analyzed={true} subjectKey="s1" />
        <AssessmentRing assessed={15} total={15} percent={100} analyzed={true} subjectKey="s2" />
        <TopicOverview subjectId="7" analyzed={false} topics={[]} totalSyllabusTopics={0} statusFilter="all" onStatusFilterChange={onFilter} />
      </>
    );
    expect(screen.getByText("0 of 5")).toBeInTheDocument();
    expect(screen.getByText("15 of 15")).toBeInTheDocument();
    expect(screen.getByText("No topics available yet")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Analyze syllabus" }));
    expect(screen.getByTestId("loc-echo").textContent).toBe("/dashboard/syllabus?subject_id=7");

    const weakTopic = {
      canonical_topic: "Gray Code Conversion",
      in_syllabus: true,
      mastery_status: "weak",
      answered_count: 3,
      correct_count: 1,
      incorrect_count: 2,
      accuracy_percent: 33.3,
      answered_accuracy_percent: 33.3,
      distinct_answered_question_count: 3,
      first_response_accuracy_percent: 33.3,
      repeated_answered_exposure_count: 0,
      evidence_sufficiency: "sufficient",
      unresolved_mistakes: 2,
      due_cards: 1,
    };

    renderUi(
      <TopicOverview subjectId="7" analyzed={true} topics={[weakTopic]} totalSyllabusTopics={1} statusFilter="strong" onStatusFilterChange={onFilter} />
    );
    expect(screen.getByText("No topics match this filter.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clear filter" }));
    expect(onFilter).toHaveBeenCalledWith("all");

    renderUi(
      <TopicOverview subjectId="7" analyzed={true} topics={[weakTopic]} totalSyllabusTopics={1} statusFilter="all" onStatusFilterChange={onFilter} />
    );
    fireEvent.click(screen.getByRole("button", { name: /Gray Code Conversion/i }));
    expect(screen.getByText("Overall practice accuracy")).toBeInTheDocument();
    expect(screen.getByText("Accuracy on answered questions")).toBeInTheDocument();
    expect(screen.getByText("First-attempt accuracy")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Practise this topic" }));
    expect(screen.getAllByTestId("loc-echo").at(-1).textContent).toBe(
      "/dashboard/adaptive?subject_id=7&topic=Gray+Code+Conversion"
    );
  });
});
