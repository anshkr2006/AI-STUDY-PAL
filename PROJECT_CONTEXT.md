# AI Study Pal V2 — Project Context

**Branch:** `feature/premium-ui-redesign` | **Latest Implementation Commit:** `5c2e2be`

## 1. Technology Stack

- **Frontend**: React 19 (`^19.3.1`), React Router DOM (`^7.18.8`), Tailwind CSS v4 (`@tailwindcss/vite`), Framer Motion (`^15.0.3`), Lucide React, Vite 8 (`^8.4.3`).
- **Backend**: Python, Flask `3.1.3`, Flask-SQLAlchemy `3.1.1`, Flask-Migrate `4.1.0` (Alembic), Flask-Login `0.6.3`, Flask-WTF `1.3.0` (CSRF), Flask-Limiter `4.1.1`, Flask-CORS `6.0.5`, Werkzeug `3.1.9`.
- **Database**: PostgreSQL 17 (`ai_study_pal_v2`) with `psycopg` `3.3.10`.
- **PDF & NLP/Analytics**: PyMuPDF (`pymupdf` `2.2`), `scikit-learn` `1.10.0`, `numpy` `2.5.5`, `pandas` `3.1.2`, `networkx` `3.7`, optional `sentence-transformers` / Gemini API.
- **Testing & CI**: `pytest` `9.2.0`, Playwright (isolated headless Chromium/Edge), GitHub Actions (`.github/workflows/ci.yml`), Docker & Docker Compose.

## 2. Repository Structure

```text
AI-Study-Pal-V2/
├── .github/workflows/ci.yml
├── backend/
│   ├── app/
│   │   ├── __init__.py          # App factory, CORS, LoginManager, CSRF, Limiter, Blueprints
│   │   ├── config.py            # Config classes & production secret/CORS validation
│   │   ├── extensions.py        # db, migrate, login_manager, csrf, limiter, cors
│   │   ├── models/              # SQLAlchemy models (17 tables)
│   │   ├── routes/              # REST API Blueprints (/api/*)
│   │   └── services/            # PDF, NLP, Gap, PYQ, Quiz, Weakness, Planner, Viva, SM-2, AI
│   ├── migrations/              # Alembic database migrations
│   ├── tests/                   # 18 pytest modules (49 tests)
│   ├── requirements.txt
│   └── run.py
├── frontend/
│   ├── src/
│   │   ├── api/                 # Fetch client + per-module API modules
│   │   ├── components/
│   │   │   ├── dashboard/       # Sidebar, Header, NavIcon (Lucide), AnalyticsOverview
│   │   │   ├── motion/          # ScrollPrimitives (Aurora, SplitText, ContainerScroll, Ticker)
│   │   │   ├── ui/              # DesignPrimitives (SurfaceCard, SectionHeader, ModalShell)
│   │   │   └── <module>/        # materials, syllabus, pyq, quizzes, planner, viva, revision, subjects, settings
│   │   ├── config/navigation.js # Grouped sidebar nav definitions
│   │   ├── context/             # AuthContext, ThemeContext
│   │   └── pages/               # LandingPage (/), LoginPage (/login), SignupPage (/signup), DashboardPage (/dashboard/*)
│   ├── index.html
│   └── package.json
├── docker-compose.yml
├── AGENTS.md
├── PROJECT_CONTEXT.md
├── DEVELOPMENT_PROGRESS.md
├── NEXT_STEPS.md
└── SETUP.md
```

## 3. Database Schema & Relationships (PostgreSQL)

- `users`: `id`, `name`, `email` (unique, indexed), `password_hash`, `default_daily_hours`, `default_quiz_difficulty`, `external_ai_consent`, `created_at`, `updated_at`.
- `subjects`: `id`, `user_id` -> `users.id`, `name`, `subject_code`, `semester`, `description`, timestamps.
- `study_documents` & `document_pages`: `id`, `user_id`, `subject_id`, `title`, `category` (`syllabus`, `notes`, `pyq`), `stored_filename`, `processing_status`, `page_count`; child `document_pages` stores `page_number` and `text_content`.
- `syllabus_analyses` & `syllabus_topics`: `id`, `user_id`, `subject_id`, `syllabus_document_id`, `overall_coverage`, `covered_count`, `partial_count`, `missing_count`; child `syllabus_topics` stores `unit_name`, `topic_name`, `status`, `coverage_score`, `matched_references`, `recommendation`.
- `pyq_analyses` & `pyq_questions`: `id`, `user_id`, `subject_id`, `analysis_summary`; child `pyq_questions` stores `exam_year`, `marks`, `topic_name`, `unit_name`, `question_text`, `cluster_id`.
- `quiz_question_bank`, `quiz_attempts`, `quiz_responses`: stores manual & source-grounded MCQs, timed attempts, per-question responses, and scores.
- `topic_prerequisites`: `id`, `user_id`, `subject_id`, `topic_name`, `prerequisite_topic`.
- `study_plans` & `study_plan_tasks`: `id`, `user_id`, `subject_id`, `exam_date`, `daily_hours`, `survival_mode`; child tasks store `scheduled_date`, `topic_name`, `duration_hours`, `status`, `priority_reason`.
- `viva_sessions` & `viva_turns`: interactive viva session metadata and turn-by-turn Q&A + rubric scores/feedback.
- `revision_cards` & `revision_logs`: SM-2 state (`easiness_factor`, `interval_days`, `repetitions`, `next_review_date`) and review history.

## 4. API Endpoints (`/api/*`)

- **Health**: `GET /api/health`, `GET /api/health/db`
- **Auth**: `GET /api/auth/csrf-token`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET /api/auth/preferences`, `PATCH /api/auth/preferences`
- **Subjects**: `GET/POST /api/subjects`, `GET/PATCH/DELETE /api/subjects/<subject_id>`
- **Documents**: `GET/POST /api/documents`, `GET/DELETE /api/documents/<document_id>`, `GET /api/documents/<document_id>/download`, `GET /api/documents/<document_id>/preview`
- **Syllabus**: `POST /api/syllabus/extract`, `POST /api/syllabus/analyze`, `GET /api/syllabus/analyses`, `GET/DELETE /api/syllabus/analyses/<analysis_id>`
- **PYQ**: `POST /api/pyq/analyze`, `GET /api/pyq/analyses`, `GET/DELETE /api/pyq/analyses/<analysis_id>`, `PATCH /api/pyq/questions/<question_id>`
- **Quizzes**: `GET/POST /api/quizzes/questions`, `POST /api/quizzes/start`, `POST /api/quizzes/attempts/<attempt_id>/submit`, `GET /api/quizzes/attempts`, `GET /api/quizzes/attempts/<attempt_id>`
- **Weakness**: `GET /api/weakness/subjects/<subject_id>/analysis`, `POST /api/weakness/prerequisites`, `DELETE /api/weakness/prerequisites/<prereq_id>`
- **Planner**: `GET/POST /api/planner/plans`, `PATCH /api/planner/tasks/<task_id>`, `POST /api/planner/plans/<plan_id>/reschedule`, `DELETE /api/planner/plans/<plan_id>`
- **Viva**: `GET/POST /api/viva/sessions`, `POST /api/viva/sessions/<session_id>/answer`, `POST /api/viva/sessions/<session_id>/complete`
- **Revision**: `GET /api/revision/queue`, `POST /api/revision/cards`, `POST /api/revision/cards/generate`, `POST /api/revision/cards/<card_id>/review`, `DELETE /api/revision/cards/<card_id>`
- **Analytics & AI**: `GET /api/analytics/overview`, `GET /api/ai/status`, `POST /api/ai/ask`, `POST /api/ai/search`

## 5. Authentication & Security Flow

1. Frontend calls `GET /api/auth/csrf-token` and attaches `X-CSRFToken` on state-changing requests (`credentials: "include"`).
2. `POST /api/auth/login` (rate-limited) verifies Werkzeug password hash and sets an `HttpOnly`, `SameSite=Lax` (`Secure` in production) Flask-Login session cookie.
3. Protected routes use `@login_required` and scope all SQLAlchemy queries by `current_user.id`.

## 6. NLP Algorithms & Scoring Formulas

- **Syllabus Extraction (`nlp_service.py`)**: Parses `Unit X:` and `Unit Number: X` / `Title:` / `Content Summary:` blocks, rejoins hyphenated line breaks (`UV-\nEPROM`), preserves category-qualified single-letter topics (`Latches: D`, `Latches: T`), and stops before Books/Practical/CO-PO sections.
- **Keyword & TF-IDF Matching (`nlp_service.py`)**: `_stem_token()` normalizes plurals (`Adders` -> `adder`, `K-maps` -> `k-map`), splits hyphenated sub-terms (`UV-EPROM` -> `eprom` at `0.7` partial credit), and powers both `keyword_overlap_score()` and `TfidfVectorizer`.
- **Syllabus Coverage Formula (`syllabus_analyzer.py`)**:
  - `raw_score(t, c) = min(1.0, 0.55 * semantic_sim + 0.45 * keyword_overlap)`
  - Chunks detected as assignments/question sheets (`is_assignment_or_question_chunk`) cannot grant `"covered"` status; assignment-only matches are marked `status="partial"`, `coverage_type="assignment_mention"`, capped at `0.39`.
  - Explanatory thresholds: `covered >= 0.45`, `partial >= 0.20`, `missing < 0.20`.
  - Summary: `overall_coverage = round((sum(coverage_score) / total_topics) * 100, 1)`; `covered_rate = round((covered_count / total_topics) * 100, 1)`.
- **PYQ Classification (`pyq_analyzer.py`)**: Combines stemmed TF-IDF (`0.40`), full-question keyword overlap (`0.45`), and first-sentence overlap (`0.15`), with a `0.85` multiplier on generic qualifier topics (`Concepts`, `Basics`, `Overview`).
- **Quiz Generation (`quiz_generator.py`)**: Skips assignment/question-sheet chunks and header/imperative lines; returns `[]` when explanatory prose is insufficient.

## 7. Frontend Design System

- **Palette (Dark Primary)**: Background `#080B14`, Secondary `#0D1220`, Surface Cards `#111827`, Primary Accent `#6366F1`, Secondary Accent `#A78BFA`, Success `#34D399`, Primary Text `#F8FAFC`, Secondary Text `#A1A9BC` (plus Light Theme via `data-theme="light"`).
- **Typography & Icons**: `Space Grotesk` headings, `Inter` body text, `lucide-react` icons.
- **Motion**: Framer Motion with `<MotionConfig reducedMotion="user">`, compositor-only `transform`/`opacity` animations (`120-200ms` interactions, `400-600ms` reveals).
