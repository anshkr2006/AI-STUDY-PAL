# AI Study Pal V2 — Development Progress

Branch: `v2-development` (backup at `backup-before-core-features`)

## Baseline (Completed Prior to Master Task)
- [x] PostgreSQL integration (`ai_study_pal_v2`), SQLAlchemy, Flask-Migrate, `/api/health/db`
- [x] User model, registration, Flask-Login session auth, CSRF protection, rate limiting
- [x] Auth frontend (`/login`, `/signup`, `/dashboard`), Main Dashboard & Sidebar
- [x] My Subjects module (`Subject` model, CRUD APIs, React UI, Dashboard integration)

## Master Task Phases

- [x] **Phase 1 — Study Material Management** (Document model, PyMuPDF + OCR fallback, secure storage, CRUD/preview/download APIs, frontend UI)
- [x] **Phase 2 — Syllabus vs Notes Gap Analyzer** (Unit/topic extraction, editable topics, embeddings + keyword fallback, coverage scoring, PostgreSQL persistence, UI)
- [ ] **Phase 3 — Previous Year Question Paper Analyzer** (Question/year/marks extraction, topic grouping, semantic repetition detection, analytics charts, UI)
- [ ] **Phase 4 — Intelligent Quiz System** (Topic quizzes, MCQs, difficulty levels, source-grounded generation + manual bank, timers, attempts, review UI)
- [ ] **Phase 5 — Adaptive Weakness Detection** (Topic mastery, NetworkX prerequisite graph, diagnostic questions, weak vs untested tracking, recommendations)
- [ ] **Phase 6 — Intelligent Study Planner** (Dynamic schedule, Exam Survival Mode, task completion, missed task rescheduling, prerequisite-aware allocation)
- [ ] **Phase 7 — AI Viva Simulator** (Interactive text-based examiner, follow-ups, rubric scoring, clarity assessment, viva history)
- [ ] **Phase 8 — Smart Revision System** (SM-2 spaced repetition, flashcards, recall tests, today's queue, upcoming schedule)
- [ ] **Phase 9 — Performance Analytics Dashboard** (Real DB metrics, interactive charts, empty states, next recommended task)
- [ ] **Phase 10 — AI and NLP Integration** (Centralized AI service layer, embeddings, chunking, RAG, Gemini optional provider with consent, caching, fallbacks)
- [ ] **Phase 11 — Premium UI and UX Redesign** (Light/dark theme toggle, Framer Motion with reduced-motion, toast notifications, skeletons, profile/settings)
- [ ] **Phase 12 — Security, Testing and Optimization** (Full security audit, labelled educational dataset evaluation, backend/E2E/lint/build verification)
- [ ] **Phase 13 — Deployment Preparation** (Docker, Docker Compose, GitHub Actions CI, production config, comprehensive README.md)
