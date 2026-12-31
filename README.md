<h1>
  <img src="frontend/public/asp-logo.svg" alt="AI Study Pal ASP Logo" width="44" height="44" align="absmiddle" />
  &nbsp;AI Study Pal
</h1>

An offline-first, evidence-grounded academic preparation platform that turns university syllabi, lecture notes, and previous year question papers (PYQs) into connected study workflows—covering gap analysis, adaptive practice, mistake tracking, spaced repetition, mock examinations, and exam readiness.

[![React](https://img.shields.io/badge/React-19.3-61DAFB?logo=react&logoColor=white)](#8-technology-stack)
[![Vite](https://img.shields.io/badge/Vite-8.4-646CFF?logo=vite&logoColor=white)](#8-technology-stack)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4.3-06B6D4?logo=tailwindcss&logoColor=white)](#8-technology-stack)
[![GSAP](https://img.shields.io/badge/GSAP-3.15-88CE02?logo=greensock&logoColor=white)](#8-technology-stack)
[![Framer Motion](https://img.shields.io/badge/Framer_Motion-15.0-0055FF)](#8-technology-stack)
[![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)](#8-technology-stack)
[![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)](#8-technology-stack)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)](#8-technology-stack)
[![Pytest](https://img.shields.io/badge/Pytest-9.2-0A9EDC?logo=pytest&logoColor=white)](#12-testing)
[![Playwright](https://img.shields.io/badge/Playwright-1.66-2EAD33)](#12-testing)

[Overview](#3-project-overview) • [Platform Preview](#5-platform-preview) • [Core Features](#6-core-features) • [Architecture](#7-system-architecture) • [Setup](#10-installation-and-local-setup) • [Testing](#12-testing) • [Security](#13-security-and-privacy)

---

## 3. Project Overview

University students routinely juggle scattered lecture PDFs, multi-unit syllabi, and years of past exam papers without a clear view of what is actually covered, what is missing, or which topics deserve priority before an exam.

**AI Study Pal** addresses this by linking every preparation step to the student's own uploaded PDFs and practice history:
- Core document parsing, syllabus gap analysis, PYQ clustering, quiz generation, mistake tracking, spaced repetition, timed mock exams, study planning, and readiness aggregation run **fully offline** without requiring paid external AI APIs.
- External Gemini API features (streaming AI Mentor and optional question/flashcard generation) remain **strictly opt-in** behind explicit user consent and daily quota controls.

---

## 4. What Makes AI Study Pal Different

- **Syllabus-Grounded Learning:** Topics extracted from your syllabus PDF become the canonical reference across notes coverage, quizzes, adaptive practice, mistake tracking, mock exams, and readiness.
- **Page-Cited Evidence:** PyMuPDF extracts text page by page so syllabus matches, revision flashcards, Viva evaluations, and AI Mentor answers point back to exact document titles and page numbers while prioritizing explanatory lecture notes over unsolved question papers.
- **Connected Academic Workflows:** Wrong quiz or mock-exam MCQs flow into the Mistake Notebook, repeated mistakes feed Adaptive Practice and Exam Priorities, and resolved concepts can be converted directly into SM-2 revision flashcards.
- **Honest Metrics:** The platform distinguishes between syllabus breadth, quiz accuracy, independent practice evidence, and repeated exposures rather than conflating retries with new mastery.

---

## 5. Platform Preview

> All screenshots below use an isolated synthetic demonstration account (`Demo Student`) and synthetic course materials.

| Landing Experience (Blueprint V2) | Academic Dashboard |
|---|---|
| ![Landing Page](docs/screenshots/landing-page.png) | ![Academic Dashboard](docs/screenshots/dashboard.png) |

| Syllabus Gap Analyzer | Exam Readiness Dashboard |
|---|---|
| ![Syllabus Analyzer](docs/screenshots/syllabus-analyzer.png) | ![Exam Readiness Dashboard](docs/screenshots/exam-readiness.png) |

| Adaptive Practice | Mock Exam Simulator |
|---|---|
| ![Adaptive Practice](docs/screenshots/adaptive-practice.png) | ![Mock Exam Simulator](docs/screenshots/mock-exam-simulator.png) |

| Study Planner | Profile & Account Settings |
|---|---|
| ![Study Planner](docs/screenshots/study-planner.png) | ![Profile and Account Settings](docs/screenshots/profile-settings.png) |

| Login | Signup |
|---|---|
| ![Login](docs/screenshots/login.png) | ![Signup](docs/screenshots/signup.png) |

| Email OTP Verification | Forgot Password |
|---|---|
| ![Email Verification](docs/screenshots/email-verification.png) | ![Forgot Password](docs/screenshots/forgot-password.png) |

| Reset Password |
|---|
| ![Reset Password](docs/screenshots/reset-password.png) |

---

## 6. Core Features

- **Authentication, Email OTP, Password Recovery, Profile Settings & Active Sessions:** Session-cookie authentication (`Flask-Login`), `HttpOnly`/`SameSite=Lax` cookies, CSRF protection (`Flask-WTF`), login/auth rate limiting (`Flask-Limiter`), 6-digit signup email OTP verification (`PendingRegistration` + keyed-HMAC `EmailVerificationChallenge`), single-use 256-bit password recovery (`PasswordResetToken`), `session_version` cross-browser revocation, Google Identity Services sign-in/linking/disconnect (with last-login-method protection), `/dashboard/settings` Profile & Account Settings (Unicode name editing, Pillow WebP avatar crop/EXIF-strip storage in `backend/instance/avatars/`, existing-email OTP verification, Change/Set Password with fresh verification for Google-only accounts), and server-backed **Devices & Sessions** management (`AuthSession` table `9c5e2b7f31a8`, remember-me restoration & revocation, remote sign-out detection, and bounded `flask cleanup-sessions` maintenance).

![Devices & Sessions in Profile & Settings](docs/screenshots/devices-sessions.png)
- **Data & Privacy, Data Export & Account Deletion:** Dedicated `Data & Privacy` settings (`external_ai_consent` management, fresh-verified ZIP data export via `/api/auth/account/export` excluding all credentials/tokens), `Danger Zone` permanent account deletion (`/api/auth/account/delete` with summary counts, `DELETE` confirmation, durable `.pending-account-cleanup` post-commit file recovery, and `flask cleanup-sessions` maintenance), plus public draft `/privacy` and `/terms` pages.

![Data & Privacy in Profile & Settings](docs/screenshots/data-privacy.png)

![Account Deletion Summary Modal](docs/screenshots/account-deletion-summary.png)
- **Real-Time Password Strength Meter:** Lazy-loaded client-side `@zxcvbn-ts` estimator on `/signup` (`onFocus` preload, zero network calls, `role="meter"` accessibility, reusable `PasswordMatchIndicator`).
- **Subject Management:** Full CRUD (`name`, `subject_code`, `semester`, `description`), search, semester filtering, and strict per-user ownership isolation.
- **Study Material Management:** Private PDF uploads categorized as `notes`, `syllabus`, or `pyq` with deformable `TaffyUploadButton` live XHR progress, preview, download, and deletion.
- **PDF Processing:** `%PDF-` magic-byte validation, PyMuPDF page-numbered text extraction, optional Tesseract OCR fallback, and content-aware `evidence_selector.py` passage classification.
- **Syllabus Gap Analysis:** Line-boundary-preserving unit/topic extraction (preserving terms like `8085`, `Excess-3`, `BCNF`, `RAID 5`, `4-bit adder`), editable topics, and TF-IDF/embedding coverage scoring.
- **Previous Year Question (PYQ) Analysis:** Multi-paper extraction, repeat-group clustering, unknown-marks preservation, and `OR` internal-choice detection.
- **Practice and Quizzes:** Offline PDF-grounded MCQ generation, configurable difficulty (`easy`, `medium`, `hard`), countdown timer, and persisted attempt history.
- **Adaptive Practice:** Concept-transfer and retry session composition, active-item answer privacy, reload resume, and automatic Mistake Notebook synchronization.
- **Mistake Notebook:** Deduplicated mistake records, individual/batch/repeated-only retry sessions, and one-click conversion to SM-2 flashcards.
- **Smart Revision:** SM-2 spaced repetition scheduling, Today's Queue, duplicate prevention, and explanatory-note card grounding.
- **AI Viva:** One-question-at-a-time oral practice, semantic paraphrase/contradiction evaluation (`academic_answer_evaluator.py`), and prerequisite follow-ups.
- **AI Mentor:** SSE streaming RAG assistant (`Stop`, `Retry`, `Continue Generating`), Markdown/KaTeX rendering, collapsible chat history, and offline extractive fallback.
- **Exam Priority Engine:** Explainable topic ranking combining PYQ frequency, learning gap, preparation gap, and staleness, plus Survival Mode (`<= 7` days) and contextual `?subject_id=&topic=` deep links.
- **Mock Exam Simulator:** Five exam modes (`Full Syllabus`, `University Pattern`, `Weakness Based`, `Survival Mock`, `Custom Exam`), server-authoritative UTC timer, lazy idempotent expiry finalization, monotonic `revision_seq` autosave, and section/topic breakdowns.
- **Personalized Exam Readiness:** Read-only `GET /api/readiness/overview?subject_id=<id>` aggregation (`readiness_engine.py`) with mastery breakdown, syllabus breadth ring, and non-mutating Next Action card.
- **Learning Insights:** Deterministic topic-level trend detection (`learning_insights.py`), preparation summary, and prioritized recommendations.
- **Study Planner:** Prerequisite-ordered daily schedules, capacity-aware task assignment, exam-day exclusion by default, and persistent task completion checkboxes.
- **Dark and Light Themes:** Blueprint V2 drafting-paper theme system (`DayNightToggle`), Concept 03 `ASP` negative-space monogram with standalone mouse-following `EyeFollow` eyes (and password-focus eye closure), `prefers-reduced-motion` support, and scoped `CornerSwingTransition` dashboard navigation.
- **GSAP Cinematic Introduction & Animated Entry Selection:** Feature-flagged (`VITE_LANDING_V2_ENABLED`), lazy-loaded 7-scene GSAP introduction playing seamlessly after the unchanged `0–100%` `BlueprintIntro` loader, followed by the GSAP-animated `EntrySelectionModal` (`How would you like to start?`) with interactive owl eyes and a permanent `Try Demo` entry point.
- **Ephemeral Guest Demo Mode (`a4d8f2c1b9e7`):** Server-backed 60-minute isolated guest sessions (`POST /api/guest/start`, `GET /api/guest/status`, `POST /api/guest/consent`, `POST /api/guest/exit`) preloaded with 3 synthetic courses (**Operating Systems**, **DBMS**, **Computer Networks**), PyMuPDF PDFs, syllabus/PYQ analyses, quizzes, flashcards, mistakes, and a study plan. Enforces server-side quotas (`3` subjects, `1` extra PDF `<= 5 MB`, `3` quizzes, `1` mock exam, `1` Viva, `3` opt-in Gemini calls under a separate `100`/day `guest_global` budget), blocks auth/profile/export/deletion endpoints (`403 GUEST_RESTRICTED`), discards guest data on signup/login/exit/expiry, and supports scheduled cleanup via `flask --app run.py cleanup-guests` (or `.\scripts\cleanup-guests.ps1`).

| Guest Entry Selection (Desktop) | Guest Demo Dashboard |
|---|---|
| ![Guest Entry Selection](docs/screenshots/guest-entry-popup.png) | ![Guest Demo Dashboard](docs/screenshots/guest-dashboard.png) |

| Guest Settings Restriction | Guest Entry Selection (Mobile) |
|---|---|
| ![Guest Settings Restriction](docs/screenshots/guest-settings-restricted.png) | ![Guest Entry Selection Mobile](docs/screenshots/guest-entry-mobile.png) |

---

## 7. System Architecture

```mermaid
flowchart LR
    User["Student Browser<br/>React 19, Vite 8, Tailwind v4"] -->|"/api/* + X-CSRFToken"| Proxy["Vite Dev Proxy / Reverse Proxy"]
    Proxy --> API["Flask 3.1 REST API<br/>Blueprints, Flask-Login, CSRF, Limiter"]
    API --> Engines["Academic & NLP Engines<br/>PyMuPDF, TF-IDF, ONNX MiniLM, SM-2, Evaluator"]
    API --> Readiness["Readiness & Priority Engines<br/>readiness_engine, learning_insights, exam_priority"]
    API --> DB[("PostgreSQL 17<br/>38 Relational Tables / 22 Migrations")]
    API --> Mail["Email Service<br/>Mailpit Dev / Brevo HTTPS API"]
    API --> Uploads["Private Storage<br/>uploads/ & avatars/"]
    Engines -.->|"Opt-in Only + Quota (50/450; Guest 3/100)"| Gemini["Gemini API<br/>google-genai"]
```

---

## 8. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19.3, React Router 7.18, Vite 8.4, Tailwind CSS 4.3, Framer Motion 15.0 (`LazyMotion`), GSAP 3.15 + `@gsap/react`, `@zxcvbn-ts`, KaTeX, Lucide React |
| **Backend** | Python 3.14, Flask 3.1, SQLAlchemy 2.1, Flask-Migrate 4.1 (Alembic 1.20), Flask-Login 0.6, Flask-WTF 1.3, Flask-Limiter 4.1 |
| **Database** | PostgreSQL 17 (`psycopg` 3.3); isolated SQLite in-memory/temp for unit & Playwright E2E tests |
| **NLP & Graph** | PyMuPDF 2.2, scikit-learn 1.10, pandas 3.1, NumPy 2.5, NetworkX 3.7, optional ONNX Runtime 1.32 MiniLM embeddings |
| **Optional AI** | Google Gen AI SDK (`google-genai` 3.12), strictly gated by user consent and centralized daily quota |
| **Testing** | Pytest 9.2, Vitest 5.1, React Testing Library 16.3, ESLint 10, Playwright 1.66 |

---

## 9. Academic Intelligence

AI Study Pal separates four distinct signals so students see accurate progress without inflated scores:

1. **Syllabus Coverage:** Measures how well uploaded lecture notes cover each extracted syllabus topic (`covered`, `partial`, `missing`).
2. **Quiz Accuracy:** Reflects submitted quiz attempts (`QuizAttempt` / `QuizResponse`) grouped against canonical syllabus topics.
3. **Independent Evidence vs. Repeated Attempts:** `readiness_engine.py` uses `compute_question_fingerprint` and `is_identical_retry` to exclude identical retries of previously seen questions from independent readiness denominators while still tracking `repeated_answered_exposure_count` for transparency.
4. **Exam Readiness:** Represents **assessed syllabus breadth and observed practice evidence** (`assessed_syllabus_topics / total_syllabus_topics` alongside mastery tiers). It is **not** a predicted or guaranteed examination score.

---

## 10. Installation and Local Setup

### Prerequisites
- **Python 3.14** (or 3.12+)
- **Node.js 20+** and `npm`
- **PostgreSQL 17**

### 1. Backend Setup (Windows PowerShell)

```powershell
cd backend
python -m venv venv
& ".\venv\Scripts\Activate.ps1"
pip install -r requirements.txt
```

Create `backend/.env` from `backend/.env.example` (never commit `.env`), then initialize or upgrade the database:

- **Fresh Database Setup:**
  ```powershell
  flask --app run.py db upgrade
  ```
- **Upgrading an Existing Database:**
  Back up your PostgreSQL database with `pg_dump` before running pending Alembic migrations:
  ```powershell
  flask --app run.py db upgrade
  ```

Start the backend server (`http://127.0.0.1:5000`):
```powershell
python run.py
```

### 2. Frontend Setup

```powershell
cd frontend
npm install
```

Start the Vite dev server (`http://localhost:5173`):
```powershell
npm run dev
```

### GSAP Landing Feature Flag (`VITE_LANDING_V2_ENABLED`)
- **Production default:** Disabled (`false` in `frontend/.env.example`) so production builds run only the original `0–100%` `BlueprintIntro` loader unless explicitly enabled.
- **Local preview:** Create `frontend/.env.development.local` (Git-ignored) with `VITE_LANDING_V2_ENABLED=true`. Delete it or set `false` to restore the original startup immediately.

---

## 11. Environment Variables

| File | Variable | Purpose | Example Placeholder |
|---|---|---|---|
| `backend/.env` | `DATABASE_URL` | PostgreSQL connection string | `postgresql+psycopg://user:password@127.0.0.1:5432/ai_study_pal_v2` |
| `backend/.env` | `SECRET_KEY` | Flask session & CSRF signing key (>=32 chars in prod) | `replace-with-long-random-secret` |
| `backend/.env` | `AUTH_OTP_HMAC_SECRET` | Dedicated >=32-char HMAC key for OTP digests (required in prod) | `replace-with-a-dedicated-random-hmac-secret` |
| `backend/.env` | `MAIL_ENABLED` | Enable SMTP email delivery (`true` required in prod) | `true` |
| `backend/.env` | `MAIL_SERVER` / `MAIL_PORT` | SMTP host/port (Mailpit dev: `127.0.0.1:1025`) | `127.0.0.1` / `1025` |
| `backend/.env` | `MAIL_TRANSPORT` | Email transport (`smtp` for Mailpit/TLS, `brevo` for HTTPS API) | `smtp` (dev) / `brevo` (prod) |
| `backend/.env` | `BREVO_API_KEY` | Brevo v3 HTTPS API key (required when `MAIL_TRANSPORT=brevo`) | `your-brevo-api-key` |
| `backend/.env` | `EMAIL_DAILY_TOTAL_LIMIT` / `EMAIL_DAILY_SIGNUP_LIMIT` | Persistent UTC-day email budget (`280` total, `230` signup, `50` security reserved) | `280` / `230` |
| `backend/.env` | `MAIL_DEFAULT_SENDER` | Sender address for verification & reset emails | `AI Study Pal <noreply@aistudypal.local>` |
| `backend/.env` | `PUBLIC_APP_URL` | Trusted public origin for reset links (`https://` in prod) | `http://localhost:5173` |
| `backend/.env` | `GOOGLE_AUTH_ENABLED` | Enable server-side Google ID-token sign-in | `false` |
| `backend/.env` | `GOOGLE_CLIENT_ID` | Google OAuth Web Client ID (public ID, no client secret) | `your-client-id.apps.googleusercontent.com` |
| `backend/.env` | `GEMINI_API_KEY` | Optional Gemini API key (opt-in only) | `your-gemini-api-key` |
| `backend/.env` | `AI_PROVIDER` | Optional AI provider identifier | `gemini` |
| `backend/.env` | `ENABLE_LOCAL_EMBEDDINGS` | Enable local ONNX MiniLM embeddings (`model.onnx` FP32 or `model_quint8_avx2.onnx` INT8) | `false` |
| `backend/.env` | `ONNX_MODEL_FILENAME` | Optional ONNX weights filename (`model.onnx` FP32 or `model_quint8_avx2.onnx` INT8; auto-falls back to INT8 if `model.onnx` is absent) | `model.onnx` |
| `backend/.env` | `ONNX_GRAPH_OPT_LEVEL` | ONNX Runtime graph optimization (`basic` recommended for low-RAM containers) | `basic` |
| `frontend/.env*` | `VITE_API_BASE_URL` | Optional API origin (empty uses Vite proxy) | `""` |
| `frontend/.env*` | `VITE_LANDING_V2_ENABLED` | Enable GSAP cinematic landing intro | `false` |
| `frontend/.env*` | `VITE_GOOGLE_AUTH_ENABLED` | Show official Continue with Google button | `false` |
| `frontend/.env*` | `VITE_GOOGLE_CLIENT_ID` | Google OAuth Web Client ID (must match `GOOGLE_CLIENT_ID`) | `""` |

---

## 12. Testing

### Commands

```powershell
# Backend unit & API suite (from backend/)
pytest -q

# Frontend lint, unit tests, and production build (from frontend/)
npm run lint
npm test
npm run build

# Playwright E2E suite (from frontend/, requires built dist/)
$env:E2E_PYTHON = "..\backend\venv\Scripts\python.exe"  # or python3 on Linux/macOS
npx playwright test
```

### Verified Test Summary (`main` — Phase 8N.4)
- **Backend Pytest (`pytest -q`):** **`279 passed, 11 skipped, 3 warnings in 76.00s`** (the `11` skipped are opt-in PostgreSQL tests when `STUDY_PAL_TEST_POSTGRES_URL` is unset)
- **Isolated PostgreSQL 17 Integration (`scripts/run-pg17-tests.ps1`):** **`11 passed in 6.83s`** (`test_postgres_integration.py` + `test_mock_exam_postgres_concurrency.py`, including reversible `b5e9a3d2c4f8` migration)
- **Frontend ESLint (`npm run lint`):** `0` errors
- **Full Vitest (`npm test`):** **`22` files, `90 passed`** (`12.00s`)
- **Production Vite Build (`npm run build`):** `924ms`
- **Playwright E2E (`npx playwright test`, 4 projects × 17 specs):** **`89 passed, 3 skipped (12.4m)`** (`3` intentional skips on non-`desktop-dark` copies of the `320px–1920px` responsive sweep)
- **Redacted Gitleaks Scan:** `backend/app` and `backend/migrations`: `0` leaks found (`gitleaks git --redact` across 279 commits found only `8` pre-existing synthetic test-fixture strings)

---

## 13. Security and Privacy

- **Session & CSRF Protection:** Authenticated state-changing routes (`POST`, `PATCH`, `DELETE`) enforce `@login_required` and `X-CSRFToken` validation; credentials and session tokens are never stored in `localStorage`.
- **Strict Ownership Isolation:** Every subject, document, analysis, quiz, mistake, mock exam, plan, and readiness query filters by `current_user.id` and returns `404` for unowned resources.
- **Private Upload & Avatar Storage:** Uploaded PDFs (`backend/instance/uploads/`) and user avatars (`backend/instance/avatars/`) live outside web-served directories with `%PDF-` / Pillow magic checks, EXIF/GPS metadata stripping, and strict ownership checks; active mock exam and adaptive endpoints omit answer keys, rubrics, and explanations until submission.
- **Opt-In External AI:** Uploaded PDF text is treated as untrusted data; Gemini calls require explicit `external_ai_consent` and respect per-user (`50/day`) and global (`450/day`) quotas.

---

## 14. Project Roadmap

### Completed
- Core Auth, Subjects, Private PDF Upload & PyMuPDF Extraction
- Syllabus Gap Analyzer, PYQ Clustering, Study Planner & Survival Mode
- Practice Quizzes, Adaptive Practice, Mistake Notebook, Smart Revision (SM-2) & AI Viva
- Streaming RAG AI Mentor, Exam Priority Engine, Mock Exam Simulator, Exam Readiness & Learning Insights
- Blueprint V2 Design System, Micro-Interactions, Real-Time Password Strength Meter, Official ASP Brand Identity & GSAP Cinematic Landing V2
- Phase 8H Email OTP Verification, Single-Use Password Recovery, Continue with Google (`6f9a2d4c81e3`, `7a3c9e5d10f2`), Profile & Account Settings (`8b4d1f6a20c9`), Active Sessions & Device Management (`9c5e2b7f31a8`), and Account Deletion, Data Export & Privacy Controls (`/privacy`, `/terms`)
- Phase 8I Academic Intelligence, Question Quality, Unified Answer Evaluation, Adaptive Mastery, Syllabus/PYQ Precision, Mentor/Viva, and Interactive Mock Exam `OR` Alternatives
- Phase 8J Ephemeral Guest Demo Experience & Animated Entry Selection (`a4d8f2c1b9e7`)

### Planned
- **Multi-choice (>2) OR alternative groups** in `MockExamsSection` and `mock_exam_engine.py`.

---

## 15. Documentation & Governance

- [Documentation Index](docs/README.md)
- [Local Setup Guide](docs/guides/SETUP.md)
- [Testing Guide](docs/guides/TESTING_GUIDE.md)
- [Architecture & API Context](docs/architecture/PROJECT_CONTEXT.md)
- [Design System](docs/architecture/DESIGN_SYSTEM.md)
- [Roadmap](docs/history/ROADMAP.md)
- [Contributing Guide](CONTRIBUTING.md)
- [Security Policy](SECURITY.md)
- [Share Feedback](https://forms.gle/ChAinnox3MtbYWQj7)

---

## 16. Developer

**Developed by Ansh Kumar**  
GitHub: [https://github.com/anshkr2006](https://github.com/anshkr2006)

---

## 16. License

No license file is currently assigned in this repository; all existing repository terms remain unchanged.
