<div align="center">
  <img src="frontend/public/asp-logo.svg" alt="AI Study Pal Logo" width="56" height="56" />
  <h1>AI Study Pal</h1>
  <p><strong>Study with a plan.</strong></p>
  <p>
    An AI-powered study platform that helps students identify syllabus gaps, analyze previous-year
    papers and prepare for exams through personalized practice.
  </p>
  <p>
    <a href="https://ai-study-pal-production.up.railway.app"><strong>Live Demo (Public Beta)</strong></a>
    &nbsp;·&nbsp;
    <a href="https://forms.gle/ChAinnox3MtbYWQj7"><strong>Share Feedback</strong></a>
    &nbsp;·&nbsp;
    <a href="docs/SCREENSHOTS.md"><strong>Screenshot Gallery</strong></a>
  </p>
</div>

> **Limited-Time Public Beta · No Sign-Up Required:** Try the live deployment at
> [ai-study-pal-production.up.railway.app](https://ai-study-pal-production.up.railway.app) using
> **Guest Demo** — a temporary 60-minute workspace preloaded with three sample courses (Operating
> Systems, DBMS, and Computer Networks) plus space for up to 3 personal PDFs (5 MB each).

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="AI Study Pal Academic Dashboard" width="100%" />
</p>

---

## Problem & Solution

Students often juggle scattered lecture PDFs, multi-unit syllabi, and years of past exam papers
without a clear view of what is actually covered or whether repeated retries are masking weak topics.

**AI Study Pal** anchors every workflow to the student's uploaded syllabus and study materials:
- **Syllabus-Grounded Structure:** Parsed syllabus topics act as the canonical index across notes
  coverage, quizzes, adaptive practice, mistake tracking, mock exams, and readiness.
- **Page-Cited Evidence:** PyMuPDF extracts text page by page so explanations, flashcards, Viva
  evaluations, and AI Mentor answers point back to exact document titles and page numbers.
- **Local AI + Opt-In Gemini Processing:** Core PDF parsing, syllabus gap analysis, PYQ clustering,
  quiz generation, SM-2 spaced repetition, mock exams, and readiness scoring run **locally** using
  TF-IDF, rule-based NLP, and optional local ONNX INT8 MiniLM embeddings. External Gemini API
  features (streaming AI Mentor and optional generation) remain **strictly opt-in** behind explicit
  user consent and daily quotas.
- **Honest Readiness Metrics:** Assessed syllabus breadth, independent practice evidence, and
  repeated attempts are tracked separately so retries never inflate mastery.

---

## Platform Highlights

| Landing & Guest Entry | Syllabus Gap Analyzer |
|---|---|
| ![Guest Entry Selection](docs/screenshots/guest-entry-popup.png) | ![Syllabus Gap Analyzer](docs/screenshots/syllabus-analyzer.png) |

| Mock Exam Simulator | Exam Readiness Dashboard |
|---|---|
| ![Mock Exam Simulator](docs/screenshots/mock-exam-simulator.png) | ![Exam Readiness Dashboard](docs/screenshots/exam-readiness.png) |

See all 20 desktop and mobile views in the [Screenshot Gallery](docs/SCREENSHOTS.md).

---

## Core Capabilities

### Academic Workflows
- **Subjects & Private PDF Library:** Per-user isolated CRUD, `%PDF-` magic-byte checks, PyMuPDF
  page-numbered extraction, and optional Tesseract OCR fallback.
- **Syllabus & PYQ Analyzers:** Line-boundary-preserving topic extraction (`8085`, `Excess-3`,
  `BCNF`, `RAID 5`), local coverage scoring (`covered`, `partial`, `missing`), repeat-group PYQ
  clustering, and `OR` internal-choice detection.
- **Quizzes, Adaptive Practice & Mistake Notebook:** Grounded MCQ generation, concept-transfer
  sessions, active-item answer privacy, deduplicated mistake tracking, and one-click SM-2 flashcard
  conversion.
- **Smart Revision & AI Viva:** SM-2 spaced repetition queue and one-question-at-a-time oral practice
  with paraphrase/contradiction-aware grading.
- **Mock Exam Simulator & Exam Priority:** Five exam modes (`Full Syllabus`, `University Pattern`,
  `Weakness Based`, `Survival Mock`, `Custom Exam`), interactive `OR` alternatives without
  double-counting marks, server-authoritative UTC timer, and monotonic `revision_seq` autosave.
- **Streaming AI Mentor & Study Planner:** SSE streaming RAG assistant with Markdown/KaTeX rendering,
  local extractive fallback, and prerequisite-ordered study schedules.

### Auth, Privacy & Experience
- **Security & Account Controls:** `Flask-Login` `HttpOnly`/`SameSite=Lax` sessions, `Flask-WTF`
  CSRF protection, `Flask-Limiter` rate limiting, 6-digit email OTP verification, single-use
  256-bit password recovery, Google Identity Services sign-in/linking, server-backed **Devices &
  Sessions** revocation, fresh-verified ZIP data export, and atomic permanent account deletion.
- **Design & Accessibility:** Dark/light Blueprint themes, `ASP` monogram with cursor-tracking eyes,
  and `prefers-reduced-motion` support.

---

## System Architecture

```mermaid
flowchart TB
    Browser["Student Browser<br/>React 19 · Vite 8 · Tailwind CSS v4"]
    API["Flask 3.1 + Gunicorn<br/>Blueprints · Auth · CSRF · Rate Limiter"]
    LocalAI["Local AI & NLP Engines<br/>PyMuPDF · TF-IDF · ONNX INT8 MiniLM · SM-2"]
    Analytics["Readiness & Priority Engines<br/>readiness · insights · exam_priority"]
    DB[("PostgreSQL 17 (Neon)<br/>38 Tables · 23 Migrations")]
    Storage["Private Object Storage<br/>Local Filesystem / S3 Bucket"]
    Mail["Transactional Email<br/>Mailpit (Dev) / Brevo HTTPS (Prod)"]
    Gemini["External Gemini API<br/>google-genai (Opt-In + Quota)"]

    Browser -->|"/api/* + X-CSRFToken"| API
    API --> LocalAI
    API --> Analytics
    API --> DB
    API --> Storage
    API --> Mail
    LocalAI -.->|"User Consent Required"| Gemini
```

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19.3, React Router 7.18, Vite 8.4, Tailwind CSS 4.3, Framer Motion 15 (`LazyMotion`), GSAP 3.15, `@zxcvbn-ts`, KaTeX, Lucide React |
| **Backend** | Python 3.14, Flask 3.1, Gunicorn, SQLAlchemy 2.1, Flask-Migrate 4.1 (Alembic), Flask-Login, Flask-WTF, Flask-Limiter |
| **Database** | PostgreSQL 17 (`psycopg` 3.3); isolated SQLite for unit and Playwright E2E runs |
| **Local AI & NLP** | PyMuPDF 2.2, scikit-learn 1.10, pandas 3.1, NumPy 2.5, NetworkX 3.7, ONNX Runtime 1.32 (`all-MiniLM-L6-v2` INT8) |
| **Storage & Email** | Local filesystem / `boto3` S3-compatible private bucket; Mailpit SMTP (dev) / Brevo v3 HTTPS API (prod) |
| **Optional External AI** | Google Gen AI SDK (`google-genai`), gated by explicit user consent and centralized daily quotas |

---

## Engineering Achievements

- **74.5% ONNX Model Size Reduction:** Switched production embeddings from FP32 `model.onnx`
  (**86.22 MB**) to SHA-256-verified INT8 `model_quint8_avx2.onnx` (**21.98 MB**), cutting isolated
  Windows peak RSS from `311.73 MB` to `229.79 MB` and model load time from `1867.64 ms` to
  `138.61 ms` while preserving `58/58` academic benchmark checks.
- **50% Lower Cold Idle Memory:** Lazy-loaded heavyweight scientific/PDF dependencies (`scikit-learn`,
  `pymupdf`, `numpy`, `google.auth`), reducing cold idle backend RSS from `218.87 MB` to `109.38 MB`.
- **512 MiB Linux Container Verification:** Configured single-thread ONNX Runtime CPU limits,
  `MALLOC_ARENA_MAX=2`, and single-worker threaded Gunicorn (`--workers 1 --threads 4 --max-requests 500`),
  verified in GitHub Actions under `--memory=512m --memory-swap=512m --cpus=1` across a 15-minute
  soak, concurrency, and worker-recycling suite.
- **Restart-Safe Storage Cleanup:** Added a `PendingStorageDeletion` queue so local or S3-compatible
  bucket deletions survive process restarts without leaving orphaned files.

---

## Testing & Quality Assurance

- **Frontend ESLint (`npm run lint`):** `0` errors
- **Vitest (`npx vitest run --maxWorkers=2`):** `24` test files, `96` tests passing
- **Playwright E2E (`desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light`):** `108 passed, 8 skipped` (`0` failures; the `8` skipped are intentional project-scoped skips)
- **Backend & PostgreSQL 17:** Verified via `pytest -q` and `scripts/run-pg17-tests.ps1` (see [TESTING_GUIDE.md](docs/guides/TESTING_GUIDE.md))

<details>
<summary><strong>Local Installation & Test Commands</strong></summary>

### Prerequisites
- **Python 3.12+** (tested on Python 3.14), **Node.js 20+**, and **PostgreSQL 17**

### 1. Backend
```powershell
cd backend
python -m venv venv
& ".\venv\Scripts\Activate.ps1"
pip install -r requirements.txt
Copy-Item .env.example .env   # Configure local values; never commit .env
flask --app run.py db upgrade
python run.py
```

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. For local email OTP testing, start Mailpit (`127.0.0.1:1025` SMTP /
`127.0.0.1:8025` inbox UI) via `scripts/start-mailpit.ps1`.

### 3. Running Tests
```powershell
# Backend tests (from backend/)
pytest -q

# Frontend lint, unit tests, and production build (from frontend/)
npm run lint
npm test
npm run build

# Playwright E2E suite (from frontend/)
$env:E2E_PYTHON = "..\backend\venv\Scripts\python.exe"
npx playwright test
```

</details>

<details>
<summary><strong>Environment Configuration (Placeholders Only)</strong></summary>

All secrets belong in Git-ignored `.env` files (`backend/.env` and `frontend/.env.development.local`).

| Variable | Scope | Purpose | Placeholder |
|---|---|---|---|
| `DATABASE_URL` | Backend | PostgreSQL connection URI | `postgresql+psycopg://user:password@localhost:5432/ai_study_pal_v2` |
| `SECRET_KEY` | Backend | Session & CSRF signing key (`>=32` chars in prod) | `replace-with-secure-random-secret` |
| `AUTH_OTP_HMAC_SECRET` | Backend | Dedicated `>=32`-char OTP HMAC key | `replace-with-dedicated-hmac-secret` |
| `PUBLIC_APP_URL` | Backend | Trusted origin for auth links (`https://` in prod) | `http://localhost:5173` |
| `MAIL_TRANSPORT` / `BREVO_API_KEY` | Backend | `smtp` (Mailpit) or `brevo` (Brevo v3 HTTPS API) | `smtp` / `your-brevo-api-key` |
| `STORAGE_BACKEND` / `S3_*` | Backend | `local` or `s3` private object storage | `local` |
| `ENABLE_LOCAL_EMBEDDINGS` | Backend | Enable local ONNX MiniLM embeddings (`true`/`false`) | `false` |
| `ONNX_MODEL_FILENAME` | Backend | `model_quint8_avx2.onnx` (INT8) or `model.onnx` (FP32) | `model_quint8_avx2.onnx` |
| `GOOGLE_AUTH_ENABLED` / `GOOGLE_CLIENT_ID` | Backend | Optional Google Identity Services ID-token verification | `false` / `your-client-id.apps.googleusercontent.com` |
| `GEMINI_API_KEY` | Backend | Optional external Gemini API key (opt-in only) | `your-gemini-api-key` |
| `VITE_LANDING_V2_ENABLED` | Frontend | Optional GSAP cinematic intro flag | `false` |
| `VITE_GOOGLE_AUTH_ENABLED` / `VITE_GOOGLE_CLIENT_ID` | Frontend | Show Continue with Google button | `false` / `""` |

See [`backend/.env.example`](backend/.env.example), [`frontend/.env.example`](frontend/.env.example),
and [`docs/deployment/railway.env.example`](docs/deployment/railway.env.example) for full details.

</details>

---

## Deployment, Privacy & Documentation

- **Deployment:** Single-domain containerized deployment via [`Dockerfile`](Dockerfile) and
  [`railway.toml`](railway.toml) (Flask + Gunicorn serving the built Vite SPA), paired with Neon
  PostgreSQL, a private S3-compatible bucket, and Brevo HTTPS email. See
  [RAILWAY_DEPLOYMENT_GUIDE.md](docs/deployment/RAILWAY_DEPLOYMENT_GUIDE.md).
- **Security & Privacy:** Strict `current_user.id` ownership isolation (`404` on unowned resources),
  `X-CSRFToken` enforcement, EXIF-stripped WebP avatars, untrusted-input PDF isolation, and
  vulnerability reporting via [SECURITY.md](SECURITY.md).
- **Docs:** [Documentation Index](docs/README.md) · [Setup Guide](docs/guides/SETUP.md) ·
  [Architecture](docs/architecture/PROJECT_CONTEXT.md) ·
  [Design System](docs/architecture/DESIGN_SYSTEM.md) ·
  [Contributing](CONTRIBUTING.md)

---

## Author, Support & License

- **Developer:** Ansh Kumar ([GitHub](https://github.com/anshkr2006))
- **Support & Privacy:** [aistudypal.support@gmail.com](mailto:aistudypal.support@gmail.com)
- **Feedback:** [Public Beta Feedback Form](https://forms.gle/ChAinnox3MtbYWQj7)
- **License:** No license file is currently assigned in this repository; all existing repository
  terms remain unchanged.
