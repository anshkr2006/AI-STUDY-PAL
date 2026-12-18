# AI Study Pal V2

An adaptive academic intelligence platform for university students that analyzes study materials, identifies weak concepts, and generates personalized preparation plans.

## Implemented Features

1. **Authentication & Session Security**: Registration, login/logout (`Flask-Login`), `HttpOnly`/`SameSite=Lax` cookies, CSRF protection (`Flask-WTF`), and login rate limiting (`Flask-Limiter`).
2. **My Subjects**: Full subject CRUD (`name`, `subject_code`, `semester`, `description`), search, semester filtering, and strict per-user isolation.
3. **Study Material Management**: Secure PDF uploads (syllabus, notes, PYQs) stored outside public directories with `%PDF-` magic-byte validation, PyMuPDF page-numbered text extraction, optional Tesseract OCR fallback, preview, download, and deletion.
4. **Syllabus vs Notes Gap Analyzer**: Unit & topic extraction, editable topic lists, TF-IDF/embedding + keyword similarity scoring, unit-wise coverage visualization, and page-level evidence references.
5. **Previous Year Question Paper (PYQ) Analyzer**: Question/year/marks extraction (treating missing marks as unknown), syllabus topic grouping, NetworkX semantic repetition detection, interactive analytics charts, and question correction.
6. **Intelligent Quiz System**: Topic-specific MCQs (`easy`, `medium`, `hard`), manual question bank + source-grounded generation, countdown timer, answer hiding prior to submission, and attempt history.
7. **Adaptive Weakness Detection**: Real quiz-attempt mastery tracking distinguishing untested vs. weak/developing/strong topics, plus NetworkX prerequisite graphs for diagnostic checks.
8. **Intelligent Study Planner**: Prerequisite-ordered daily schedules, **Exam Survival Mode** (`<= 7` days or manual toggle), task completion tracking, and missed-task rescheduling.
9. **AI Viva Simulator**: One-question-at-a-time oral exam practice, adaptive prerequisite follow-ups, rubric-based scoring (labeled as automated estimates), and viva history.
10. **Smart Revision System**: SM-2 spaced repetition flashcards, study-material card generation, Today's Queue, and upcoming schedule.
11. **Performance Analytics Dashboard**: Real PostgreSQL-backed KPIs, subject-wise progress, quiz accuracy trends, weak/strong concepts, upcoming exams, and recommended next study task.
12. **Centralized AI/NLP Service**: Semantic search, chunking, RAG with explicit external-AI consent, prompt-injection sanitization, caching, and local extractive fallback.
13. **Dark/Light Theme & Motion**: Accessible theme toggle, `prefers-reduced-motion` support, and Settings & Profile view.

## Architecture Diagram

```mermaid
flowchart LR
    Client["React + Vite + Tailwind CSS\n(Theme, Router, AuthContext)"] -->|/api/*| Proxy["Vite Dev Proxy / Nginx"]
    Proxy --> Flask["Flask REST API\n(Blueprints, Login, CSRF, Limiter)"]
    Flask --> NLP["NLP & Scheduling Engines\n(PyMuPDF, scikit-learn, NetworkX, SM-2)"]
    Flask --> DB[("PostgreSQL 17\n13 Relational Tables")]
    Flask --> Storage["Private Upload Storage\n(backend/instance/uploads)"]
    NLP -.->|Optional, With User Consent| Gemini["Gemini API"]
```

## Technology Stack

- **Frontend:** React 19, React Router, Vite, Tailwind CSS v4, Framer Motion
- **Backend:** Python 3.14, Flask 3.1, Flask-SQLAlchemy, Flask-Migrate (Alembic), Flask-Login, Flask-WTF, Flask-Limiter
- **NLP / Graph:** PyMuPDF, scikit-learn, pandas, NumPy, NetworkX, optional Gemini API
- **Database:** PostgreSQL 17
- **Testing & CI:** Pytest, Playwright, GitHub Actions

## Database Schema (13 Tables)

- `users` (`id`, `name`, `email`, `password_hash`, `created_at`, `updated_at`)
- `subjects` (`id`, `user_id` FK, `name`, `subject_code`, `semester`, `description`, `created_at`, `updated_at`)
- `study_documents` (`id`, `user_id` FK, `subject_id` FK, `title`, `category`, `original_filename`, `stored_filename`, `mime_type`, `file_size`, `page_count`, `extraction_status`, `extraction_error`, `ocr_used`, `created_at`, `updated_at`)
- `document_pages` (`id`, `document_id` FK, `page_number`, `text_content`, `char_count`)
- `syllabus_analyses` & `syllabus_topics`
- `pyq_analyses` & `pyq_questions`
- `quiz_question_bank`, `quiz_attempts`, & `quiz_responses`
- `topic_prerequisites` (`id`, `user_id` FK, `subject_id` FK, `topic_name`, `prerequisite_topic`)
- `study_plans` & `study_plan_tasks`
- `viva_sessions` & `viva_turns`
- `revision_cards` & `revision_logs`

## Key API Endpoints

- **Health**: `GET /api/health`, `GET /api/health/db`
- **Auth**: `GET /api/auth/csrf-token`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET/PATCH /api/auth/preferences`
- **Subjects**: `GET/POST /api/subjects`, `GET/PATCH/DELETE /api/subjects/<id>`
- **Documents**: `GET/POST /api/documents`, `GET/DELETE /api/documents/<id>`, `GET /api/documents/<id>/preview`, `GET /api/documents/<id>/download`
- **Syllabus Gap**: `POST /api/syllabus/extract`, `POST /api/syllabus/analyze`, `GET /api/syllabus/analyses`, `GET/DELETE /api/syllabus/analyses/<id>`
- **PYQ Analyzer**: `POST /api/pyq/analyze`, `GET /api/pyq/analyses`, `GET/DELETE /api/pyq/analyses/<id>`, `PATCH /api/pyq/questions/<id>`
- **Quizzes**: `GET/POST /api/quizzes/questions`, `POST /api/quizzes/start`, `POST /api/quizzes/attempts/<id>/submit`, `GET /api/quizzes/attempts`
- **Weakness**: `GET /api/weakness/subjects/<id>/analysis`, `POST /api/weakness/prerequisites`, `DELETE /api/weakness/prerequisites/<id>`
- **Planner**: `GET/POST /api/planner/plans`, `PATCH /api/planner/tasks/<id>`, `POST /api/planner/plans/<id>/reschedule`, `DELETE /api/planner/plans/<id>`
- **AI Viva**: `GET/POST /api/viva/sessions`, `POST /api/viva/sessions/<id>/answer`, `POST /api/viva/sessions/<id>/complete`
- **Smart Revision**: `GET /api/revision/queue`, `POST /api/revision/cards`, `POST /api/revision/cards/generate`, `POST /api/revision/cards/<id>/review`, `DELETE /api/revision/cards/<id>`
- **Analytics & AI**: `GET /api/analytics/overview`, `GET /api/ai/status`, `POST /api/ai/ask`, `POST /api/ai/search`

## Local Setup & Run (Windows PowerShell)

### 1. Backend Setup
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Configure SECRET_KEY and DATABASE_URL in .env, then run migrations:
flask --app run:app db upgrade
python run.py
```

### 2. Frontend Setup
```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Frontend: `http://localhost:5173` · Backend: `http://127.0.0.1:5000`

## Deployment Guide (Docker Compose)

1. Create a root `.env` file with `POSTGRES_PASSWORD` and a strong 32+ character `SECRET_KEY`.
2. Start the stack:
   ```bash
   docker compose up --build -d
   ```
3. Apply database migrations inside the backend container:
   ```bash
   docker compose exec backend flask --app run:app db upgrade
   ```
4. Access the application at `http://localhost:8080`. Uploaded PDFs persist in the `uploads_data` Docker volume, and PostgreSQL data persists in `pgdata`.

## Test Results

- **Backend (`pytest -v`)**: `44 passed` (covering Auth, Preferences Persistence, Security/CORS, Subjects, Documents, Syllabus Gap, PYQ, Quizzes, Weakness, Planner, Viva, Revision, Analytics, AI/RAG, and Labelled NLP Evaluation).
- **Labelled NLP Evaluation (`test_nlp_evaluation.py`)**: `6/6 (100.0%)` syllabus coverage classification, `6/6 (100.0%)` PYQ topic classification on the manually labelled test set.
- **Frontend Production Build (`npm run build`)**: Route-based code splitting via `React.lazy` + `Suspense` (main chunk `265.32 kB` / `84.14 kB` gzipped, zero >500 kB warnings).
- **Playwright Isolated Chromium E2E**: Verified Signup, Login, Subject creation, PDF uploads, Syllabus Gap, PYQ Analyzer, Quizzes, Adaptive Weakness Detection, Study Planner, AI Viva, Smart Revision, Persisted Preferences, Theme Toggle, desktop & mobile (`390x844`) responsiveness, and Logout with `0` unexpected console/page errors.

## Known Limitations

- **Scanned PDF OCR**: Local OCR fallback requires the `tesseract` binary and `pytesseract`; when unavailable on the host, scanned PDFs are honestly flagged as `partial` extraction.
- **External LLM**: Gemini RAG is disabled by default (`AI_PROVIDER=local`) and requires `GEMINI_API_KEY` plus explicit per-request `external_consent: true`; otherwise, local extractive retrieval is used.
- **Rate Limiting Storage**: Defaults to `memory://` for local development; configure `RATELIMIT_STORAGE_URI` (e.g., Redis) for multi-worker production deployments.
