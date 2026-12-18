# AI Study Pal V2 — Development Progress

**Active Branch:** `feature/premium-ui-redesign`  
**Latest Implementation Commit:** `5c2e2be` (`Apply unified dark/light design tokens across all academic modules`)  
**Backup Branches:** `backup-before-core-features`, `backup-before-premium-ui`

## 1. Completed Features

- **Core Platform & Auth**: PostgreSQL 17 integration, Flask-Migrate, User model, registration, Flask-Login sessions, CSRF protection, login rate limiting, persisted study preferences (`default_daily_hours`, `default_quiz_difficulty`, `external_ai_consent`).
- **All 13 Master Phases**:
  - Phase 1: Study Material Management (PyMuPDF page extraction, OCR fallback when Tesseract is installed, secure non-public upload storage, preview/download/delete).
  - Phase 2: Syllabus vs Notes Gap Analyzer (unit/topic extraction, editable topics, assignment-vs-notes distinction, documented coverage scoring formula).
  - Phase 3: PYQ Analyzer (multi-line question/year/marks parsing, topic mapping, semantic repetition clustering).
  - Phase 4: Intelligent Quiz System (source-grounded + manual MCQs, answer hiding until submit, timers, attempt history).
  - Phase 5: Adaptive Weakness Detection (NetworkX prerequisite graphs, weak vs untested separation, diagnostic recommendations).
  - Phase 6: Intelligent Study Planner (prerequisite-ordered daily/weekly schedules, Exam Survival Mode, missed-task rescheduling).
  - Phase 7: AI Viva Simulator (turn-by-turn oral practice, rubric scoring, clarity feedback).
  - Phase 8: Smart Revision System (SM-2 spaced repetition queue & flashcards).
  - Phase 9: Performance Analytics Dashboard (100% real PostgreSQL metrics & empty states).
  - Phase 10: Centralized AI & NLP Layer (local-first TF-IDF/NetworkX, optional Gemini with explicit user consent).
  - Phase 11: Premium UI/UX Redesign (public landing page at `/`, Aurora hero, Container Scroll Reveal, sticky-scroll showcase, Bento grid, FAQ accordion, split-screen auth, grouped sidebar, `NumberTicker`, Lucide icons, dark/light themes).
  - Phase 12 & 13: Security hardening, real-world DECA PDF validation, Docker/Compose, GitHub Actions CI, lazy code splitting.

## 2. Latest Verified Test Results

- **Backend Pytest Suite (`backend\venv\Scripts\pytest.exe`)**: **`49 passed in 48.87s`** (including `test_academic_accuracy_regressions.py` and `test_nlp_evaluation.py`).
- **Frontend Production Build (`npm run build`)**: Passed in `4.10s` (`2729` modules transformed; CSS `60.09 kB` / `10.11 kB` gzip; `LandingPage` `31.56 kB` / `9.88 kB` gzip; `DashboardPage` `31.02 kB` / `8.05 kB` gzip; `index` `265.62 kB` / `84.27 kB` gzip).
- **Playwright Isolated Browser E2E**: `MULTI_VIEWPORT_E2E_OK | viewports=6 | modules=10 | page_errors=0` across `360px`, `390px`, `768px`, `1024px`, `1440px`, and `1920px`.
- **Real-World DECA PDF Validation**:
  - Extracted `6` units and `63` topics (preserving `Latches: D`, `Latches: T`).
  - Matched `UV-EPROM` to `EPROM` and separated `27` assignment mentions from `0` explanatory lecture notes (`overall_coverage: 16.7%`, `covered_rate: 0.0%`).
  - Mapped `6/6` DECA PYQ questions (`2025`, `5.0` marks each) to exact syllabus topics.
  - Skipped quiz generation (`0` MCQs) on assignment-only tutorial sheets lacking explanatory prose.

## 3. Known Limitations

- **Scanned Image-Only PDFs**: Require Tesseract OCR installed on the host OS; without it, empty/scanned PDFs return `partial` status with a clear message.
- **Docker Verification**: `docker` CLI is not installed on this Windows machine, so `docker-compose.yml` has not been executed locally.
- **Unauthenticated Console 401**: Visiting `/` or `/login` while logged out triggers a `GET /api/auth/me` `401` network log from `AuthContext` session probing (expected behavior, `page_errors=0`).
- **Offline Local Embeddings**: `ENABLE_LOCAL_EMBEDDINGS` defaults to `false` to keep startup fast; TF-IDF + stemmed keyword matching serves as the active offline engine.

## 4. Pending Improvements

- Merge `feature/premium-ui-redesign` into `v2-development` after final user sign-off.
- Run `docker compose up --build` in an environment with Docker available.
- Optionally add deeper per-module component polish (interactive Recharts/SVG tooltips in Analytics & PYQ charts) if desired.
