# AI Study Pal V2 ? Development Progress

**Active branch:** fix/core-correctness
**Phase 2 baseline:** 313b57b
**Safety backup:** backup-before-testing-infrastructure points to 313b57b. The original glass design baseline is ui-glass-redesign at b8a5f81.

## Implemented platform

The existing application includes authentication, subject CRUD, private PDF uploads and page extraction, syllabus coverage, PYQ analysis, grounded quizzes, prerequisite-based weakness detection, study planning, Viva, SM-2 revision, analytics, optional external AI and persistent preferences. The React glassmorphism interface supports dark and light themes, lazy routes and reduced-motion preferences.

Phase 1 added strict external-AI consent, capacity-limited planning with persisted unscheduled work, evidence-gated Viva, coordinated PDF/database deletion and subject-isolated analytics. Migration 15a7c9e2b401 permits unscheduled task dates and preserves same-day ordering.

## Phase 2 testing infrastructure

- A dedicated PostgreSQL 17.12 cluster was initialized locally in temporary storage. The migration test applies all historical revisions, inserts sample records at 0c49e46262ce, upgrades to 15a7c9e2b401, verifies existing rows, exercises planner persistence and verifies transactional rollback and row-lock coordination.
- Permanent Playwright configuration covers desktop and mobile Chromium in each theme with synthetic PDFs and unique accounts. It exercises registration/login/logout, subject CRUD, uploads, syllabus and PYQ analysis, quiz, planner, Viva, revision, analytics and settings/consent, with persisted state verified after reloads.
- ESLint checks frontend source and tests. Vitest and React Testing Library cover interactive controls, protected routes and API/CSRF behavior.
- CI now defines independent backend, frontend and browser jobs. PostgreSQL services use disposable test databases. A dedicated local Lighthouse command measures performance and accessibility for landing, login and authenticated dashboard using synthetic test data.
- The Framer Motion chunk warning was traced to dynamic import of its full public entry alongside static imports. A dedicated lazy feature entry removes the warning; mobile blur rendering work was reduced while keeping glass surfaces and motion behavior.

## Verified results

The final complete backend suite passed 66 tests in 26.80 seconds (63 existing plus 3 PostgreSQL integration tests). The PostgreSQL tests used an empty dedicated database and temporary upload directory. The deprecation in Alembic engine access was corrected to use the current engine property. No PostgreSQL incompatibility was observed in the tested migration, transaction and API paths.

The frontend lint command passed without warnings or errors, and all 9 component/API test cases passed. The final production build succeeded without the earlier Framer Motion chunk warning.

The four PostgreSQL-backed browser workflows passed on desktop-dark, desktop-light, mobile-dark and mobile-light, with no unexpected page errors.

Mobile Lighthouse results on the local production build:

| Page | Baseline performance | Final performance | Final accessibility |
| --- | ---: | ---: | ---: |
| Landing | 78 | 95 | 100 |
| Login | 80 | 100 | 100 |
| Authenticated dashboard | 79 | 92 | 100 |

Baseline used uncompressed assets. The final run used the same local mobile audit harness with gzip and immutable cache headers matching the new Nginx public-asset configuration. No authenticated API response is compressed by that configuration. The dashboard measurement uses an authenticated account with an empty academic workspace; the populated dashboard is exercised in E2E. Lighthouse results are lab measurements, not production traffic metrics.

## Known limitations

- Local NLP uses heuristic text similarity and estimates source alignment; full factual correctness still requires review.
- OCR requires Tesseract and optional Python OCR support.
- Rate limiting defaults to process-local memory.
- PostgreSQL tests verify an isolated cluster, not personal data. The planner migration has not been applied to the personal database during testing.
- Mobile Lighthouse performance varies with local machine load and simulated throttling. Scores above 90 were observed in the final compressed-asset run; dashboard LCP remains an opportunity for further optimization.
- Docker deployment and remote CI execution remain unverified. No push, merge or deployment was performed.

## Phase 3 academic intelligence and NLP improvements

Branch: `feature/academic-intelligence` (backup: `backup-before-academic-intelligence` at `854419f`).

- **Benchmark**: Added reproducible dev & held-out JSON datasets across DBMS, Operating Systems, Computer Networks, Digital Electronics, and Data Structures and Algorithms (`backend/benchmarks/`).
- **NLP & Syllabus Gap Analysis**: Added academic abbreviation/alias expansion and improved suffix normalization in `nlp_service.py`, plus outline/mention-only vs. explanatory prose classification, `explanation_depth`, and `coverage_reason` in `syllabus_analyzer.py`.
- **PYQ Intelligence**: Added exam-header filtering, multi-part regex support, `matched_topics`, and cross-paper repetition isolation in `pyq_analyzer.py`.
- **Quiz Generation**: Added outline-chunk skipping, evidence thresholds, and typed MCQs (`conceptual`, `application`, `comparison`, `cause_effect`) in `quiz_generator.py`.
- **AI Viva**: Added paraphrase normalization, prose-based keyword-stuffing guard, strong negation contradiction detection, `missing_concepts`, and `follow_up_question` in `viva_engine.py`.
- **Weakness Detection**: Added recency/difficulty-weighted accuracy, `consistency_score`, `confidence` (`none`/`low`/`medium`/`high`), `recommendation_reason`, and a single-answer non-mastery guard in `weakness_engine.py`.

### Verified Phase 3 held-out metrics (baseline → final)

| Module | Metric | Baseline | Final |
| --- | --- | ---: | ---: |
| Syllabus | Accuracy / Macro-F1 | `0.5000` / `0.5111` | `1.0000` / `1.0000` |
| PYQ | Extraction / Repeat F1 | `1.0000` / `0.0000` | `1.0000` / `1.0000` |
| Quiz | Case Acc / Valid MCQ | `1.0000` / `1.0000` (`[]` types) | `1.0000` / `1.0000` (`application`, `cause_effect`, `conceptual`) |
| Viva | Band Accuracy | `0.6000` (`3/5`) | `1.0000` (`5/5`) |
| Weakness | Accuracy / Macro-F1 | `0.8000` / `0.8333` | `1.0000` / `1.0000` |

*Dev split sample mistakes retained transparently:* `pyq:dev-pyq-1` transitive repeat edge `(0, 1)` bridged via cross-year question `(3)`; `viva:dev-viva-4` short partial answer scored `3.7` vs `[4.0, 8.0]`.

### Verified Phase 3 checks

- Backend `pytest`: `68 passed, 3 skipped in 23.85s` (`63` existing + `5` new Phase 3 tests; the 3 skipped are `test_postgres_integration.py` without `STUDY_PAL_TEST_POSTGRES_URL`).
- Frontend `npm run lint`: passed (`0` errors/warnings).
- Frontend `npm run test` (Vitest): `3` files, `9 passed`.
- Frontend `npm run build`: succeeded (`1.21s`).
- Playwright permanent E2E (`npx playwright test` with isolated SQLite `e2e_server.py`, Chrome + venv Python): `4 passed (6.0m)` across `desktop-dark`, `desktop-light`, `mobile-dark`, and `mobile-light`.
- Phase 3 PostgreSQL integration rerun on a fresh temporary cluster hung during background script startup and was cancelled; PostgreSQL integration tests remain unverified for Phase 3 changes (no schema or migration changes were made in Phase 3).
