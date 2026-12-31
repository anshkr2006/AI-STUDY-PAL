# AI Study Pal — Project Context & Architecture

## 1. Purpose & Vision

AI Study Pal is a **local-first adaptive academic intelligence platform** for university students. It ingests university syllabi, lecture notes, assignments, and previous year question papers (PYQs), analyzes syllabus coverage gaps with exact page citations, clusters repeated PYQ concepts, detects weak concepts via prerequisite dependency graphs, generates grounded quizzes and SM-2 flashcards, runs an AI Viva simulator, builds prerequisite-ordered study plans, and provides a streaming, RAG-backed AI Academic Mentor (English, Hindi, and Hinglish).

Core principle: **Offline-first & privacy-preserving.** Core parsing, analytics, embeddings (optional local ONNX MiniLM), planning, quizzes, Viva heuristic grading, and SM-2 spaced repetition run locally. Optional Gemini API features are strictly opt-in behind explicit user consent and centralized daily quotas.

## 2. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, Vite 8, Tailwind CSS v4 (`@tailwindcss/vite`), Framer Motion 15 (`LazyMotion` + `domMax`, `m.*`), `lucide-react`, `recharts` / custom SVG, Vitest + Testing Library, ESLint, Playwright |
| **Backend** | Python, Flask, Flask-Login, Flask-WTF (CSRF), Flask-SQLAlchemy, Flask-Migrate (Alembic), Flask-Limiter, PostgreSQL (`psycopg` v3; SQLite for isolated E2E/unit tests) |
| **Document & NLP** | PyMuPDF (`pymupdf` / `fitz`), scikit-learn (TF-IDF), NetworkX (prerequisite DAG), optional local ONNX MiniLM embeddings (`embedding_service.py`) |
| **External AI (Opt-in)** | Google Gen AI Python SDK (`google-genai`), default model `gemini-3.5-flash-lite` (configurable via `GEMINI_MODEL`), server-side `GEMINI_API_KEY` only |

## 3. Repository Structure

```text
AI-Study-Pal-V2-glass-v4/
├── backend/
│   ├── app/
│   │   ├── __init__.py          # Flask app factory (create_app)
│   │   ├── config.py            # Environment config (never commit .env)
│   │   ├── extensions.py        # db, migrate, login_manager, csrf, limiter
│   │   ├── models/              # SQLAlchemy ORM models (incl. Mistake, Adaptive, MockExam)
│   │   ├── routes/              # Flask blueprints under /api/* (incl. /api/exam-priority, /api/mock-exams)
│   │   └── services/            # Pure domain, NLP, RAG, and AI engines (incl. academic_answer_evaluator, mock_exam_engine)
│   ├── migrations/versions/     # 20 non-destructive Alembic revisions (head: 9c5e2b7f31a8)
│   ├── tests/                   # Pytest unit, regression, Postgres integration & e2e_server.py
│   └── run.py                   # Dev server entrypoint (http://127.0.0.1:5000)
├── frontend/
│   ├── index.html               # Pre-paint theme CSS & inline theme init script
│   ├── playwright.config.js     # 4 projects: desktop/mobile × dark/light
│   ├── src/
│   │   ├── api/                 # Feature API wrappers using client.js
│   │   ├── components/
│   │   │   ├── dashboard/       # AnalyticsOverview, DashboardHeader, Sidebar, NavIcon, etc.
│   │   │   ├── materials/       # MaterialsSection, UploadDocumentModal, DocumentPreviewModal
│   │   │   ├── mentor/          # MentorSection, MentorMessageContent
│   │   │   ├── motion/          # ScrollPrimitives
│   │   │   ├── planner/         # PlannerSection
│   │   │   ├── pyq/             # PyqAnalyzerSection
│   │   │   ├── quizzes/         # QuizzesSection, WeaknessPanel
│   │   │   ├── revision/        # RevisionSection
│   │   │   ├── settings/        # SettingsSection
│   │   │   ├── subjects/        # SubjectsSection + CRUD modals
│   │   │   ├── syllabus/        # SyllabusAnalyzerSection
│   │   │   ├── ui/              # Glass primitives + DayNightToggle, EyeFollow,
│   │   │   │                    # DynamicIslandNav, NewtonCradleLoader, TaffyUploadButton, AiOptInBar
│   │   │   └── viva/            # VivaSection
│   │   ├── context/             # AuthContext, ThemeContext
│   │   ├── hooks/               # useSyllabusTopicOptions
│   │   ├── lib/                 # motion.js, motion-features.js (domMax)
│   │   ├── pages/               # LandingPage, LoginPage, SignupPage, DashboardPage
│   │   └── test/                # Vitest unit tests
│   └── e2e/                     # academic-workflows.spec.js, ai-mentor.spec.js
├── AGENTS.md                    # Entry rules for all coding agents
├── AI_HANDOFF.md                # Concise resume card
├── CURRENT_STATUS.md            # Active checkpoint, known issues, next step
├── PROJECT_CONTEXT.md           # This file
├── DEVELOPMENT_HISTORY.md       # Completed phases & architectural decisions
├── DESIGN_SYSTEM.md             # Visual tokens & animation inventory
├── TESTING_GUIDE.md             # Exact commands & verified results
└── ROADMAP.md                   # Future phases
```

## 4. Database Schema & Migrations

22 non-destructive Alembic revisions in `backend/migrations/versions/` (head: `b5e9a3d2c4f8`, including `6f9a2d4c81e3` email OTP/reset, `7a3c9e5d10f2` Google auth identities, avatar fields in `8b4d1f6a20c9`, `auth_sessions` in `9c5e2b7f31a8`, guest demo fields `is_guest`/`guest_expires_at` in `a4d8f2c1b9e7`, and `email_daily_budgets` in `b5e9a3d2c4f8`):

| Revision | Table(s) / Change |
|---|---|
| `1ee3dcae15d5` | `users` (auth, `external_ai_consent`) |
| `d5533c2f2b7c` | `subjects` (per-user courses) |
| `f749fd514a0c` | `study_documents`, `document_pages` (page-preserved PDF text & category) |
| `9d803833041e` | `syllabus_analyses`, `syllabus_topics` |
| `532120e8cebc` | `pyq_analyses`, `pyq_questions` |
| `f1d77458e7f2` | `quiz_question_bank`, `quiz_attempts`, `quiz_responses` |
| `a3fc2bec30e6` | `topic_prerequisites` |
| `ff4c49f6fa2f` | `study_plans`, `study_plan_tasks` |
| `aefe600f19ed` | `viva_sessions`, `viva_turns` |
| `26e51d30fc83` | `revision_cards`, `revision_logs` (SM-2 scheduling) |
| `0c49e46262ce` | Study preferences columns on `users` |
| `15a7c9e2b401` | Allow unscheduled `study_plan_tasks` (nullable date) |
| `2b8e4c7a9103` | `mentor_conversations`, `mentor_messages`, `mentor_usage` |
| `9c5e2b7f31a8` | `auth_sessions` (active session tracking, remember-me revocation & cleanup) |
| `a4d8f2c1b9e7` | `users.is_guest`, `users.guest_expires_at` (ephemeral 60-minute Guest Demo sessions) |
| `b5e9a3d2c4f8` | `email_daily_budgets` (persistent UTC-day email quota: `280` total / `230` signup / `50` security reserved) |

All user-owned entities enforce `user_id == current_user.id` ownership checks and return `404` on cross-user access.

## 5. Backend API Endpoints (`/api/*`)

- **Health (`health.py`):** `GET /api/health`, `GET /api/health/db`
- **Guest Demo (`guest.py`):** `POST /api/guest/start`, `GET /api/guest/status`, `POST /api/guest/consent`, `POST /api/guest/exit`
- **Auth (`auth.py`):** `GET /api/auth/csrf-token`, `POST /api/auth/register` (OTP challenge), `POST /api/auth/verify-email`, `POST /api/auth/resend-otp`, `POST /api/auth/forgot-password`, `POST /api/auth/reset-password/validate`, `POST /api/auth/reset-password`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET|PATCH /api/auth/preferences`, `GET /api/auth/sessions`, `POST /api/auth/sessions/<session_id>/revoke`, `POST /api/auth/sessions/revoke-others`, `POST /api/auth/account/export-otp`, `POST /api/auth/account/export`, `GET /api/auth/account/deletion-summary`, `POST /api/auth/account/delete-otp`, `POST /api/auth/account/delete`
- **Subjects (`subjects.py`):** `GET|POST /api/subjects`, `GET|PATCH|DELETE /api/subjects/<id>`
- **Documents (`documents.py`):** `GET|POST /api/documents`, `GET|DELETE /api/documents/<id>`, `GET /api/documents/<id>/download`, `GET /api/documents/<id>/preview`
- **Syllabus (`syllabus.py`):** `POST /api/syllabus/extract`, `POST /api/syllabus/analyze`, `GET /api/syllabus/analyses`, `GET|DELETE /api/syllabus/analyses/<id>`
- **PYQ (`pyq.py`):** `POST /api/pyq/analyze`, `GET /api/pyq/analyses`, `GET|DELETE /api/pyq/analyses/<id>`, `PATCH /api/pyq/questions/<id>`
- **Quizzes (`quizzes.py`):** `GET|POST /api/quizzes/questions`, `POST /api/quizzes/start`, `POST /api/quizzes/attempts/<id>/submit`, `GET /api/quizzes/attempts`, `GET /api/quizzes/attempts/<id>`
- **Weakness (`weakness.py`):** `GET /api/weakness/subjects/<id>/analysis`, `POST /api/weakness/prerequisites`, `DELETE /api/weakness/prerequisites/<id>`
- **Planner (`planner.py`):** `GET|POST /api/planner/plans`, `PATCH /api/planner/tasks/<id>`, `POST /api/planner/plans/<id>/reschedule`, `DELETE /api/planner/plans/<id>`
- **Viva (`viva.py`):** `GET|POST /api/viva/sessions`, `POST /api/viva/sessions/<id>/answer`, `POST /api/viva/sessions/<id>/complete`
- **Revision (`revision.py`):** `GET /api/revision/queue`, `POST /api/revision/cards`, `POST /api/revision/cards/generate`, `POST /api/revision/cards/<id>/review`, `DELETE /api/revision/cards/<id>`
- **Analytics (`analytics.py`):** `GET /api/analytics/overview`
- **AI Search/Ask (`ai.py`):** `GET /api/ai/status`, `POST /api/ai/ask`, `POST /api/ai/search`
- **AI Mentor (`mentor.py`):** `GET /api/mentor/status`, `GET|POST /api/mentor/conversations`, `GET|PATCH|DELETE /api/mentor/conversations/<id>`, `POST /api/mentor/conversations/<id>/context-preview`, `POST /api/mentor/conversations/<id>/messages` (SSE streaming), `POST /api/mentor/conversations/<id>/messages/<msg_id>/{stop,retry,continue}`

## 6. AI & Domain Services (`backend/app/services/`)

| Service | Responsibility |
|---|---|
| `pdf_extractor.py`, `document_storage.py` | Page-preserved PDF extraction (PyMuPDF) and private file storage outside web root |
| `nlp_service.py`, `embedding_service.py` | Lazy-loaded chunking, keyword overlap, TF-IDF similarity, and optional ONNX MiniLM embeddings (`model.onnx` FP32 or `model_quint8_avx2.onnx` INT8 with `ORT_ENABLE_BASIC`, `batch=8`, bounded `256`-entry LRU cache) |
| `evidence_selector.py` | Content-aware passage classification (`explanatory_notes`, `worked_example`, `solved_question`, `unsolved_question`, `syllabus_list`, `metadata`), declarative prose filter, solved-PYQ answer extraction |
| `topic_matcher.py` | Canonical syllabus topic matching, alias expansion, and punctuation-safe deduplication |
| `syllabus_analyzer.py` | Unit/topic extraction (preserves terms like `8085`, `Excess-3`, `3NF`) and weighted coverage analysis |
| `pyq_analyzer.py` | Multi-line question parsing, marks/year extraction, repeated concept clustering, topic disambiguation |
| `weakness_engine.py` | Authoritative `classify_mastery_status` (`MIN_QUESTIONS_FOR_STRONG = 3`) shared with `analytics.py`, plus NetworkX prerequisite DAG |
| `quiz_generator.py`, `academic_fact_extractor.py`, `distractor_engine.py`, `numerical_question_engine.py` | Grounded MCQ generation (Phase 8I.3/8I.3A: balanced positions, factual distractors, numerical questions) |
| `academic_answer_evaluator.py`, `math_answer_evaluator.py`, `viva_engine.py` | Unified Viva & Mock evaluation (Phase 8I.4/8I.4A), deterministic math/symbolic grading, adaptive Viva follow-ups (Phase 8I.7) |
| `mock_exam_engine.py`, `readiness_engine.py`, `learning_insights.py` | Mock Exam Simulator with interactive `OR` alternatives & gradable-max scoring, read-only Exam Readiness & Learning Insights (Phase 8I.8/8I.9) |
| `sm2.py` | SM-2 spaced repetition intervals + evidence-filtered offline & Gemini flashcard generation |
| `planner_engine.py` | Prerequisite-ordered scheduling, exam-day exclusion, Survival Mode, priority labels (`High`/`Medium`/`Low`), missed-task rescheduling |
| `mentor_context.py`, `mentor_service.py` | Per-user/subject RAG context builder (notes, syllabus gaps, PYQs, quizzes, plan, revision) with categorized source labels & streaming fallback |
| `gemini_provider.py`, `ai_service.py`, `ai_quota.py` | Google Gen AI SDK wrapper (`gemini-3.5-flash-lite`), SSE streaming, timeouts, and shared daily quota (`50` user / `450` global) |
