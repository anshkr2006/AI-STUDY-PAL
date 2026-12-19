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
8. **Intelligent Study Planner**: Prerequisite-ordered daily schedules, **Exam Survival Mode** (`<= 7` days or manual toggle), task completion tracking, capacity-limited rescheduling, persistent unscheduled topics and additional study-hour reporting.
9. **AI Viva Simulator**: One-question-at-a-time oral exam practice, adaptive prerequisite follow-ups, evidence-alignment scoring (labeled as heuristic estimates), and viva history.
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
    Flask --> DB[("PostgreSQL 17\n17 Relational Tables")]
    Flask --> Storage["Private Upload Storage\n(backend/instance/uploads)"]
    NLP -.->|Optional, With User Consent| Gemini["Gemini API"]
```

## Technology Stack

- **Frontend:** React 19, React Router, Vite, Tailwind CSS v4, Framer Motion
- **Backend:** Python 3.14, Flask 3.1, Flask-SQLAlchemy, Flask-Migrate (Alembic), Flask-Login, Flask-WTF, Flask-Limiter
- **NLP / Graph:** PyMuPDF, scikit-learn, pandas, NumPy, NetworkX, optional Gemini API
- **Database:** PostgreSQL 17
- **Testing & CI:** Pytest, PostgreSQL integration tests, ESLint, Vitest, React Testing Library, Playwright, Lighthouse, GitHub Actions

## Database Schema (17 Tables)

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
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Configure SECRET_KEY and DATABASE_URL in .env, then run migrations:
flask --app run:app db upgrade
python run.py
```

#### Optional Local Neural Embeddings (`all-MiniLM-L6-v2` ONNX CPU)
Model weights are git-ignored (`backend/instance/models/`). When absent or when `ENABLE_LOCAL_EMBEDDINGS=false`, the app falls back automatically to offline hybrid word + character n-gram TF-IDF with academic aliases.

```powershell
# Download official ONNX weights locally (86.66 MB, zero network calls at runtime):
python -c "from huggingface_hub import snapshot_download; snapshot_download('sentence-transformers/all-MiniLM-L6-v2', local_dir='instance/models/all-MiniLM-L6-v2', allow_patterns=['onnx/model.onnx','tokenizer.json','config.json'])"
```

### 2. Frontend Setup
```powershell
cd frontend
npm ci
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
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

## Testing and database verification

Use Python 3.14 and Node.js 24. The test harness uses synthetic study material, independent test accounts and temporary upload storage. Never provide a personal database connection to the integration tests.

### Backend unit and API regression suite

From the backend directory in PowerShell:

```powershell
$env:PYTHON_DOTENV_DISABLED = "1"
$env:DATABASE_URL = "sqlite:///:memory:"
$env:AI_PROVIDER = "local"
$env:ENABLE_LOCAL_EMBEDDINGS = "false"
python -m pytest -v
```

The PostgreSQL integration tests skip unless explicitly enabled. Provision a fresh, empty database named with the prefix study_pal_test_ on a separate test PostgreSQL instance; then set STUDY_PAL_TEST_POSTGRES_URL to its connection URI and rerun pytest. The fixture refuses a non-empty schema. It applies the full Alembic history up to 0c49e46262ce, inserts synthetic existing records, and upgrades to 15a7c9e2b401 to verify preservation, nullable task dates and persisted task ordering. It also exercises PostgreSQL rollback, row locks and document deletion.

### Optional isolated PostgreSQL on Windows

Use installed PostgreSQL binaries (adjust the versioned folder as needed). These commands initialize their own cluster in temporary storage and use a separate loopback port. The personal PostgreSQL service is left running independently.

```powershell
$pgBin = "C:\Program Files\PostgreSQL\17\bin"
$testCluster = Join-Path $env:TEMP ("study-pal-pg-" + [guid]::NewGuid().ToString("N"))
if (Get-NetTCPConnection -State Listen -LocalPort 55432 -ErrorAction SilentlyContinue) {
    throw "Test port 55432 is in use"
}
& "$pgBin\initdb.exe" -D $testCluster -U study_pal_test -A trust -E UTF8 --no-locale
& "$pgBin\pg_ctl.exe" -D $testCluster -l (Join-Path $testCluster "server.log") -o "-h 127.0.0.1 -p 55432" -w start
& "$pgBin\createdb.exe" -h 127.0.0.1 -p 55432 -U study_pal_test study_pal_test_migrations
& "$pgBin\createdb.exe" -h 127.0.0.1 -p 55432 -U study_pal_test study_pal_test_e2e
$env:STUDY_PAL_TEST_POSTGRES_URL = "postgresql+psycopg://study_pal_test@127.0.0.1:55432/study_pal_test_migrations"
$env:STUDY_PAL_E2E_POSTGRES_URL = "postgresql+psycopg://study_pal_test@127.0.0.1:55432/study_pal_test_e2e"
```

Run the backend and E2E commands from their respective directories. Use fresh dedicated database names for subsequent runs. When finished, stop only this test cluster with `& "$pgBin\pg_ctl.exe" -D $testCluster -m fast -w stop`. The trust authentication configuration is limited to this disposable, loopback-only test cluster.

### Frontend tests

From the frontend directory:

```powershell
npm ci
npm run lint
npm run test
npm run build
npx playwright install chromium
npm run test:e2e
```

Playwright starts its own loopback server at port 5188, using an isolated SQLite database by default. A fresh, empty PostgreSQL database named with the study_pal_test_ prefix can be provided via STUDY_PAL_E2E_POSTGRES_URL. Create a new test database for each run; the server refuses existing schemas. E2E_PYTHON optionally points to the backend virtual environment's Python executable; E2E_BROWSER_PATH optionally points to an installed Chromium-compatible browser. The suite runs the academic workflow on desktop and mobile in each theme, with real API calls, synthetic PDFs and a mocked external AI provider.

### Lighthouse performance

Install Chrome or set E2E_BROWSER_PATH, then run npm run test:performance from frontend. This starts a separate isolated server at port 5189 and creates a synthetic account for authenticated dashboard measurement. Compact performance and accessibility summaries are written under frontend/lighthouse-results/. Lighthouse values vary by machine and load.

GitHub Actions executes the backend suite with a dedicated PostgreSQL 17 service, frontend lint/unit/build checks, and Playwright against a separate PostgreSQL service.

See DEVELOPMENT_PROGRESS.md for the latest measured results.

## Known Limitations

- **Scanned PDF OCR**: Local OCR fallback requires the `tesseract` binary and `pytesseract`; when unavailable on the host, scanned PDFs are honestly flagged as `partial` extraction.
- **External LLM**: Gemini RAG and the Phase 5 **AI Mentor** (`/dashboard/mentor`) use the official `google-genai` SDK with `GEMINI_MODEL` (default `gemini-3.5-flash-lite`). They require `GEMINI_API_KEY`, a persisted user consent preference, and explicit per-request `external_consent: true`; otherwise, clearly labeled local extractive retrieval is used. Daily free-tier quotas default to `MENTOR_DAILY_USER_LIMIT=10` and `MENTOR_DAILY_GLOBAL_LIMIT=200`.
- **Rate Limiting Storage**: Defaults to `memory://` for local development; configure `RATELIMIT_STORAGE_URI` (e.g., Redis) for multi-worker production deployments.

- **Academic intelligence**: local similarity and keyword-based analyses estimate source alignment. Viva scores cannot establish factual correctness, and study schedules use heuristic allocation rather than globally optimal timetabling.
