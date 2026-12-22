# AI Study Pal V2 — Current Status

> **Last Updated:** 2026-12-22  
> **Active Branch:** `feature/mock-exam-simulator` (branched from `feature/exam-priority-engine` @ `121f7090273b6f35ff692c07d36c46041306f8c4`)  
> **Latest Completed Phase:** **Phase 8E.3 — Final Evidence Correction, Documentation Audit & Safe GitHub Backup**  
> **Alembic Head:** `5e8f3c1b29d4` (16 migrations; reversible migration verified on SQLite & disposable PostgreSQL 17.12)  
> **Personal PostgreSQL Note:** Migrations `3c9f1a8d42e7` (Phase 8B), `4d7e2b9a15c8` (Phase 8C), and `5e8f3c1b29d4` (Phase 8E) have **NOT** been applied to the personal `ai_study_pal_v2` database.

## 1. Latest Completed Work (Phase 8E.1)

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

## 2. Latest Verified Test Results (Phase 8E.3)

| Suite | Result |
|---|---|
| Backend pytest | **`151 passed, 6 skipped (22.54s)`** (incl. 9-subject evaluator benchmark `2/2`: `54` core + `4` targeted = `58` evaluated cases) |
| Isolated PostgreSQL 17.12 (`psycopg` v3) | **`6 passed in 5.85s`** (incl. real 2-thread concurrent mock-exam submit + `5e8f3c1b29d4` reversibility OK) |
| Frontend ESLint (`npm run lint`) | **Passed (`0` errors)** |
| Frontend Vitest (`npm test`) | **`11/11` files, `35/35` tests passed (`4.90s`)** |
| Frontend production build (`npm run build`) | **Passed in `835ms`** (`MockExamsSection` `32.70 kB` / `8.41 kB` gzip) |
| Responsive overflow audit (`320–1920px` × light/dark) | **`16/16 OK` (`overflowIssues: []`)** (Phase 8E.2) |
| Full Playwright E2E (all 7 specs × 4 projects) | **`32 passed in 6.7m`** in Phase 8E.2 (`mock-exams.spec.js` re-verified in Phase 8E.3) |

## 3. Known Limitations (Honest)

1. Personal `ai_study_pal_v2` database has **not** yet been migrated to `3c9f1a8d42e7` or `4d7e2b9a15c8`.
2. Exam Priority scores are explainable **heuristics**, never calibrated probabilities of exam appearance.
3. `PyqQuestion` stores a single `topic_name` per existing schema rather than multi-topic arrays.
4. Offline MCQ cloze blanking (`quiz_generator.py`) can occasionally select prepositions or truncated stems on sparse/short synthetic notes (observed in Data Structures `"against"` and Thermodynamics `"processe"`/`"spontaneou"`), and honestly returns `[]` when short notes lack direct topic wording (observed on 4-sentence DBMS/OS fixtures).
5. Target routes (`/dashboard/adaptive`, `/dashboard/mistakes`, `/dashboard/revision`, `/dashboard/materials`, `/dashboard/planner`) receive `?subject_id=&topic=` from Exam Priorities, ready for future deep-link pre-filtering polish.

## 4. Exact Next Step

- Do **not** start **Phase 8F — Personalized Exam Readiness and Learning Insights** until explicitly requested.
- Next session: read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md), review [`ROADMAP.md`](./ROADMAP.md), and either begin **Phase 8F** or apply pending migrations (`3c9f1a8d42e7`, `4d7e2b9a15c8`, `5e8f3c1b29d4`) to a backed-up personal `ai_study_pal_v2` database.
