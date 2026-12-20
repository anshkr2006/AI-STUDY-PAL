# Phase 6 Progress — Academic Quality and Student Experience Upgrade

- **Branch:** `feature/academic-quality`
- **Baseline:** `feature/ai-mentor` (`9b21915`)
- **Database safety:** Personal PostgreSQL (`ai_study_pal_v2`) and private PDFs must NOT be modified during tests.

## Checklist

- [x] **Step 0 — Safety & checkpoints**: Verified branch/HEAD (`9b21915`), created `feature/academic-quality`, initialized `PHASE_6_PROGRESS.md`.
- [x] **Step 1 — Centralized Topic Matching**: Implemented `backend/app/services/topic_matcher.py` with abbreviation expansion (`sram`, `dram`, `kmap`, `fsm`, `bcnf`, etc.), canonical resolution (`exact`/`matched`/`ambiguous`/`custom`), autocomplete suggestions, and duplicate prevention. Verified with `tests/test_topic_matcher.py` (`5/5 passed`).
- [x] **Step 2 — AI Viva Grading**: Updated `viva_engine.py` to exclude syllabus docs from grading references when explanatory lecture notes exist, prevent duplicate questions within a session (`previous_questions`), and add optional consented Gemini rubric evaluation (`evaluate_viva_with_gemini`) using `ai_quota`.
- [x] **Step 3 — Intelligent Quiz Generation**: Updated `quiz_generator.py` to expand generic cloze word filters (`provides`, `frequently`, etc.), reject course codes (`ecl255`, etc.) via `is_junk_distractor()`, and add optional consented Gemini batch MCQ generation (`generate_mcqs_with_gemini`) with strict server-side validation.
- [x] **Step 4 — Smart Revision**: Upgraded `backend/app/services/sm2.py` with varied concept-specific active-recall prompts, batch + existing-card deduplication, and optional consented Gemini batch generation (`generate_flashcards_with_gemini`). Wired `topic_matcher`, `existing_prompts`, and `use_external_ai`/`external_consent` into `POST /api/revision/cards/generate`. Verified with `tests/test_revision.py` (`1/1 passed`).
- [x] **Step 5 — AI Mentor Factual Grounding**: Added authoritative DB `syllabus_metrics` (weighted coverage %, covered/partial/missing/total counts) and `pyq_metrics` (total questions, exact `repeated_groups_count`) into both Gemini context and deterministic local fallback.
- [x] **Step 6 — PYQ Analyzer**: Improved primary/secondary disambiguation in `pyq_analyzer.py` (Gray Code vs encoder, numerical Full Adder `sum and carry`/`cout`/`binary to gray`, Moore/Mealy comparison vs design) and `frontend/src/api/viva.js` consent options. Verified with `tests/test_pyq.py` (`1/1 passed`).
- [x] **Step 7 — Study Planner**: Default excludes `exam_date` from preparation days (`include_exam_day=False`), added human-readable `priority_label` (`High`/`Medium`/`Low`), and deduplicated normalized topic names. Verified with `tests/test_planner.py` (`7/7 passed`).
- [x] **Step 8 — Syllabus Analyzer**: Added collapsible unit-wise accordions, automatic topic editor collapse after analysis, hidden internal algorithm IDs, suppressed irrelevant excerpts for `missing` topics, and clearer weighted-coverage summary explanation.
- [x] **Step 9 — Targeted UI Improvements**: Upgraded `WeaknessPanel.jsx` (search, status filters, weak-first ordering, collapsed untested topics, high-contrast Practice buttons), `PlannerSection.jsx` (date grouping, daily hours/capacity, collapsed unscheduled, `High`/`Medium`/`Low` badges), and mounted `AiOptInBar` + searchable `<datalist>` syllabus topic autocomplete in `QuizzesSection`, `VivaSection`, and `RevisionSection`.
- [x] **Step 10 — Gemini Cost & Privacy**: Extracted centralized `backend/app/services/ai_quota.py` shared across Mentor, Viva, Quiz, and Revision (`50`/user, `450`/global daily budget, strict consent check, user-isolated TTL cache).
- [ ] **Step 11 — Verification**: Regression tests for remaining steps, isolated Postgres tests, full Playwright workflows, and DECA/unseen comparisons.
