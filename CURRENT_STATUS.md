# AI Study Pal V2 — Current Status

> **Last Updated:** 2026-12-22  
> **Active Branch:** `feature/exam-readiness-insights` (branched from `feature/mock-exam-simulator` @ `631409c8239cf34404f2c0c8b89b146aec75696f`)  
> **Latest Completed Phase:** **Phase 8F.2 — Personalized Learning Insights + Corner Swing Transition**  
> **Alembic Head:** `5e8f3c1b29d4` (16 migrations; no new migration required for Phase 8F.1–8F.2)  
> **Personal PostgreSQL Note:** Migrations `3c9f1a8d42e7` (Phase 8B), `4d7e2b9a15c8` (Phase 8C), and `5e8f3c1b29d4` (Phase 8E) have **NOT** been applied to the personal `ai_study_pal_v2` database.

## 1. Latest Completed Work (Phase 8F.2 + Corner Swing)

- **Personalized Learning Insights (`backend/app/services/learning_insights.py`):** Added deterministic, offline `preparation_summary`, `learning_trends` (non-overlapping same-topic, same-difficulty quiz batches `>= 2` answered Qs, `+/-15.0%` heuristic threshold), prioritized `learning_insights` (capped at `5`), and single non-mutating `recommended_action` (using only verified `useRouteContextParams` routes) to `GET /api/readiness/overview?subject_id=<id>`.
- **Corner Swing Page Transition (`frontend/src/components/blueprint/CornerSwingTransition.jsx`, `index.css`, `DashboardPage.jsx`, `MockExamsSection.jsx`):** Implemented scoped `document.startViewTransition` (`dashboard-content`) rotating outgoing dashboard content clockwise around `0% 0%` (`0deg -> 94deg`, `540ms` desktop / `400ms` mobile, `cubic-bezier(0.76, 0, 0.24, 1)`), keeping Sidebar & Header stationary, scoping `view-transition-name` strictly to `html.dashboard-swing-active` so mobile drawers stay above `z-20` headers, and bypassing during initial load, same-route query updates, `prefers-reduced-motion`, and active timed mock exams.

- **Read-Only Readiness Engine (`backend/app/services/readiness_engine.py`):** Added `compute_subject_readiness(user_id, subject_id, now=None)` aggregating syllabus coverage (`round(mean(coverage_score) * 100, 1)`), assessment breadth (`assessed_syllabus_topics`, `sufficiently_assessed_topics` requiring `>=3` distinct questions), practice evidence (`qualifying_questions`, `distinct_question_count` via `compute_question_fingerprint`, `excluded_identical_retries`, `unanswered_count`, `denominator_policy: "qualifying_questions_includes_unanswered_quiz_responses"`), topic mastery (`weakness_engine.classify_mastery_status`), subject-scoped Mistake Notebook (`reopened_count: None` where history cannot prove reopen events), revision (`due_cards = overdue_cards + due_today_cards`), finalized-only Mock Exam summary (never calling `finalize_attempt` or `check_and_finalize_if_expired`), PYQ context, `evidence_availability`, and `data_limitations`.
- **Protected Read-Only API (`backend/app/routes/readiness.py`):** Mounted `GET /api/readiness/overview?subject_id=<positive_id>` under `/api/readiness` (`401` unauthenticated, `400` missing/invalid/duplicate `subject_id`, `404` missing/unowned subject, strict allowlisted response).
- **Phase 8F.1A Evidence Integrity & N+1 Fix (`readiness_engine.py`, `adaptive_learning.py`):** Added answered-only accuracy (`answered_accuracy_percent`), `distinct_answered_question_count`, `repeated_answered_exposure_count`, `unverifiable_answered_count`, chronological `first_response_*` diagnostics (with `first_response_ambiguous_count` for equally timed conflicting responses), `mastery_supported_by_distinct_evidence` corroboration, answered-only breadth (`assessed_syllabus_topics` excludes blank-only), and `selectinload(QuizAttempt.responses)` in `adaptive_learning.py` (collapsing 250-attempt query count from `271` to flat `22` O(1) queries).
- **Non-Mutation & Isolation (`backend/tests/test_readiness.py`):** Verified **`17 passed in 8.70s`** including SQLAlchemy `before_cursor_execute` zero-write assertion, N+1 regression test (`5` vs `50` attempts), time-boundary checks, and recursive sentinel privacy checks.

- **Descriptive Rubric Calibration (`mock_exam_engine.py`):** Expanded descriptive context (`max_sentences=4/6`) so core definitions aren't clipped (DECA SRAM/DRAM moved naturally from `2.2/4` → `2.72/4`), filtered generic stop-concepts (`data`, `inside`, `made`, `retains`), added dimension marks breakdown, `covered_concepts`, `missing_concepts`, `suggested_improvement`, and `evidence_sufficiency`.
- **Honest MCQ Labeling (`quiz_generator.py`):** Verbatim cloze questions now display `"Technical cloze (definition/comparison/cause & effect/context)"` instead of `"Applied concept"`.
- **University Pattern Evidence (`mock_exam_engine.py`):** Added duplicate question detection, objective vs descriptive distribution, and explicit `OR` internal-choice notice.
- **Exam UX & Results (`MockExamsSection.jsx`):** Non-repeating 5m/1m timer warnings, online/offline save indicators, explicit palette legend (`Ans+Rev`), optional student-initiated fullscreen toggle, Section-wise & Topic-wise breakdown, and `Print / Save PDF`.

- **Offline MCQ Quality Pipeline (`evidence_selector.py`, `quiz_generator.py` — Phase 8D.2):**
  - Replaced stemmed `tokenize_keywords()` distractor pool with `_extract_display_terms()` preserving **original source spelling** (eliminates `"processe"`, `"spontaneou"`, `"cycl"`).
  - Expanded `_GENERIC_CLOZE_WORDS` to reject prepositions, determiners, auxiliaries, generic adverbs, and discourse verbs (eliminates `"against"`).
  - Added conservative heading-based section inheritance (`_extract_heading_section_sentences`) stopping at the next heading/blank line so adjacent topics never bleed (`DBMS Normalization` went from `[]` → `2` grounded MCQs; `OS Deadlocks` honestly abstains on 4-sentence sparse notes).
- **Cross-Module Contextual Navigation (`useRouteContextParams.js` — Phase 8D.2):**
  - Wired `?subject_id=&topic=` safely into `AdaptivePracticeSection`, `MistakeNotebookSection`, `QuizzesSection`, `RevisionSection`, `MaterialsSection`, and `PlannerSection` (ignores invalid/unauthorized IDs, preserves manual edits, zero auto-started sessions).
- **Priority Explanation Visibility (`ExamPrioritiesSection.jsx` — Phase 8D.2):** Gentle reduced-motion-aware `scrollIntoView` when expanding `"Why this priority?"`.

- **Syllabus Topic Segmentation (`nlp_service.py`, `109a561`):** Fixed `flush_summary()` newline flattening so adjacent topics stay separate while preserving numeric terms (`8085`, `Excess-3`, `BCNF`, `RAID 5`, `4-bit adder`).
- **Exam Priority Engine Audit & Fixes (`exam_priority_engine.py`, `a2f80b4` + Phase 8D.1):**
  - Aligned `PyqQuestion` imports and fields (`app.models.pyq`, `exam_year`, `repeat_group_id`, `topic_name`).
  - Fixed combined independent accuracy to blend both `quiz_correct + adaptive_independent_correct` over `quiz_total + adaptive_independent_total`.
  - Removed `+0.20` overlap bonus so a single wrong quiz answer is never double-counted via both `weakness_part` and `MistakeRecord`.
  - Re-normalized active weights when a subject has zero analyzed PYQs (`pyq_available: false`) so missing papers do not unfairly suppress priority.
- **Exam Configuration Usability (`ExamPrioritiesSection.jsx`):** Added persistent accessible `<label htmlFor>` labels with units for all 6 controls (`Subject`, `Exam date`, `Daily study hours`, `Revision reserve`, `Max exam marks`, `Target marks`), client-side validation, temporary-preview notice, and contextual `?subject_id=&topic=` action links.
- **Verified Root Causes of Phase 8D PDF Notes:**
  - `Unit 1: Semiconductor Memories / Moore and Mealy Machines` came strictly from the synthetic capture fixture in `capture_phase8d.mjs`, not extraction logic (verified with valid 3-unit DECA syllabus test).
  - Desktop `15h` vs mobile `"Set exam date for budget"` was caused by component unmount resetting local temporary preview `examDate` state when navigating back.
- **Portable Context:** Added consolidated [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md) (also copied to Windows Downloads outside Git).

## 2. Latest Verified Test Results (Phase 8F.2 + Corner Swing)

| Suite | Result |
|---|---|
| Focused Readiness & Insights (`tests/test_readiness.py`) | **`20 passed in 5.53s`** (isolated SQLite, incl. zero-write, N+1 scaling, & privacy checks) |
| Full Backend pytest (`pytest -q`) | **`171 passed, 6 skipped in 40.36s`** (`STUDY_PAL_TEST_POSTGRES_URL` unset) |
| Isolated PostgreSQL 17.12 (`Phase 8E.3`) | **`6 passed in 5.85s`** (not re-run in Phase 8F.1–8F.2; no schema/migration changes) |
| Frontend ESLint / Vitest / Build | **`0` errors / `12/12` (`38/38`, `9.57s`) / `863ms`** |
| Full Playwright E2E (all 8 specs × 4 projects) | **`36 passed in 6.2m`** (`desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light`) |

## 3. Known Limitations (Honest)

1. Personal `ai_study_pal_v2` database has **not** yet been migrated to `3c9f1a8d42e7` or `4d7e2b9a15c8`.
2. Exam Priority scores are explainable **heuristics**, never calibrated probabilities of exam appearance.
3. `PyqQuestion` stores a single `topic_name` per existing schema rather than multi-topic arrays.
4. Offline MCQ cloze blanking (`quiz_generator.py`) can occasionally select prepositions or truncated stems on sparse/short synthetic notes (observed in Data Structures `"against"` and Thermodynamics `"processe"`/`"spontaneou"`), and honestly returns `[]` when short notes lack direct topic wording (observed on 4-sentence DBMS/OS fixtures).
5. Target routes (`/dashboard/adaptive`, `/dashboard/mistakes`, `/dashboard/revision`, `/dashboard/materials`, `/dashboard/planner`) receive `?subject_id=&topic=` from Exam Priorities, ready for future deep-link pre-filtering polish.

## 4. Exact Next Step

- **Phase 8F.2** and **Corner Swing** are complete and verified on `feature/exam-readiness-insights`.
- Next: **Phase 8F.3 — Blueprint Readiness Dashboard** (dedicated lazy-loaded `ReadinessSection.jsx` + `AnalyticsOverview` summary card) when authorized.
