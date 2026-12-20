# Phase 6 Progress — Academic Quality and Student Experience Upgrade

- **Branch:** `feature/academic-quality`
- **Baseline:** `feature/ai-mentor` (`9b21915`)
- **Database safety:** Personal PostgreSQL (`ai_study_pal_v2`) and private PDFs must NOT be modified during tests.

## Checklist

- [x] **Step 0 — Safety & checkpoints**: Verified branch/HEAD (`9b21915`), created `feature/academic-quality`, initialized `PHASE_6_PROGRESS.md`.
- [x] **Step 1 — Centralized Topic Matching**: Implemented `backend/app/services/topic_matcher.py` with abbreviation expansion (`sram`, `dram`, `kmap`, `fsm`, `bcnf`, etc.), canonical resolution (`exact`/`matched`/`ambiguous`/`custom`), autocomplete suggestions, and duplicate prevention. Verified with `tests/test_topic_matcher.py` (`5/5 passed`).
- [ ] **Step 2 — AI Viva Grading**: Filter out syllabus metadata / assignment prompts / question-only PYQs from grading references; prioritize explanatory notes; prevent duplicate session questions; optional consented Gemini rubric evaluation + actionable feedback + ideal answer; abstain on insufficient evidence.
- [ ] **Step 3 — Intelligent Quiz Generation**: Filter document metadata & generic word blanks; reject meaningless distractors (e.g. course codes like `ecl255`); optional consented Gemini batch MCQ generation with strict server-side validation; preserve answer confidentiality before submission.
- [ ] **Step 4 — Smart Revision**: Unique, specific active-recall questions with concise answers from explanatory notes; deduplication against batch & existing user cards; optional consented Gemini batch generation; preserve SM-2 scheduling and history.
- [x] **Step 5 — AI Mentor Factual Grounding**: Added authoritative DB `syllabus_metrics` (weighted coverage %, covered/partial/missing/total counts) and `pyq_metrics` (total questions, exact `repeated_groups_count`) into both Gemini context and deterministic local fallback.
- [ ] **Step 6 — PYQ Analyzer**: Improved primary/secondary topic classification (Gray Code vs encoder, numerical Full Adder, Moore/Mealy comparison vs design); consistent topic frequency, repeated clusters, and non-double-counted marks.
- [ ] **Step 7 — Study Planner**: Exclude exam day by default unless explicit hours provided; High/Medium/Low priority labels; collapsible unscheduled tasks; date-grouped schedule; duplicate prevention.
- [ ] **Step 8 — Syllabus Analyzer**: Collapsible unit-wise groups; collapse topic editing after analysis; prevent irrelevant excerpts for missing topics; prefer explanatory notes; hide internal algorithm identifiers.
- [ ] **Step 9 — Targeted UI Improvements**: Weakness card filtering & collapsible groups, weak/developing prioritized above untested, high-contrast Practice buttons, mobile polish.
- [ ] **Step 10 — Gemini Cost & Privacy**: Centralized quota accounting across Mentor, Viva, Quiz, and Revision respecting 450 global daily budget and explicit opt-in consent; offline fallback preserved.
- [ ] **Step 11 — Verification**: Regression tests, full backend pytest, isolated Postgres tests, frontend lint/Vitest/build, Playwright workflows, and updated progress report.
