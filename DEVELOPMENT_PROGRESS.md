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
