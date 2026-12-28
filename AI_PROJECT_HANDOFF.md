# AI Study Pal V2 — Consolidated Project Handoff

> **Purpose:** Portable, self-contained technical handoff so any new AI coding assistant or developer can understand and continue **AI Study Pal V2** immediately without prior chat history.  
> **Last Updated:** 2026-12-28  
> **Repository:** `https://github.com/anshkr2006/AI-STUDY-PAL`  
> **Active Local Branch:** `feature/guest-demo-experience` (synchronized with `main`)  
> **Latest Pushed Branch:** `main` & `feature/guest-demo-experience`  
> **Current Alembic Head:** `a4d8f2c1b9e7` (21 migrations total, 37 tables; verified on SQLite, disposable PostgreSQL 17, and personal `ai_study_pal_v2`)

---

## 1. Project Purpose & Differentiators

**AI Study Pal V2** is an offline-first, evidence-grounded academic preparation web app built for university exam prep:
- Core NLP, syllabus gap analysis, PYQ deduplication, weakness/mastery tracking, adaptive practice, Mistake Notebook, Exam Priority Engine, **Mock Exam Simulator**, SM-2 Smart Revision, Study Planner, and offline AI Viva **work fully offline with zero API calls**.
- External AI (Gemini via `GEMINI_API_KEY`) is **strictly opt-in** via explicit `external_ai_consent` and centralized quota enforcement (`50` user/day, `450` global/day).
- Uploaded PDF text is treated as untrusted data; answers and questions are grounded in actual extracted passages with document title and page citations.

## 2. Current Implemented Features

- **Auth, Profile, Sessions & Privacy:** Session cookie auth, CSRF (`X-CSRFToken`), strict `user_id` ownership checks (returns `404` for unowned resources), rate limiting, email OTP & password recovery (`6f9a2d4c81e3`), Google Identity Services (`7a3c9e5d10f2`), `/dashboard/settings` Profile & Account Settings (`8b4d1f6a20c9`: Pillow WebP avatar crop/EXIF-strip in `backend/instance/avatars/`, Unicode name editing, existing-email OTP verification, Change/Set Password with fresh verification for Google-only accounts, Google disconnect with `with_for_update()` last-login-method protection), server-backed **Active Sessions & Device Management** (`9c5e2b7f31a8`: `AuthSession` validation, remember-me revocation enforcement, `DevicesSessionsCard.jsx`, code-aware remote logout detection, `flask cleanup-sessions`), **Account Deletion, Data Export & Privacy Controls** (`account_privacy_service.py`: fresh-verified ZIP export, `DataPrivacyCard`, `DangerZoneCard`, durable `.pending-account-cleanup` crash recovery, public `/privacy` & `/terms` drafts), and private PDF storage (`backend/instance/uploads/`, Git-ignored).
- **Subjects & Materials:** Subject CRUD, private PDF upload (PyMuPDF page-level extraction), category tagging (`notes`, `syllabus`, `pyq`), deformable SVG `TaffyUploadButton` with real XHR upload percentages.
- **Syllabus Analyzer:** Line-boundary-preserving unit/topic extraction (keeps numeric terms like `8085`, `Excess-3`, `BCNF`, `RAID 5`, `4-bit adder`), editable topic lists, notes coverage gap analysis.
- **PYQ Analyzer:** Multi-paper upload, question extraction, deduplication by `document_id`, either/or alternative handling, unknown marks preserved as `None`, repeat-group clustering.
- **Practice & Quizzes / Adaptive Practice:** PDF-only offline MCQ generation (zero manual bank required), canonical topic matching, answer privacy on active items, concept transfer classification, auto-resume after reload.
- **Intelligent Mistake Notebook (Phase 8B/8B.1):** Deduplicated mistake records, retry sessions, repeated-mistake tracking, one-click Smart Revision flashcard conversion, Dashboard summary.
- **Intelligent Exam Priority Engine (Phase 8D–8D.2):** Explainable topic ranking combining PYQ importance, learning gap (combined quiz + adaptive accuracy, zero double-counting), preparation gap, and staleness; re-normalized weights when no PYQs exist; labeled preview exam configuration (`Subject`, `Exam date`, `Daily study hours`, `Revision reserve`, `Max exam marks`, `Target marks`); read-only time-budget preview; Survival Mode (`days_remaining <= 7`, exam day excluded); Dashboard `Your Exam Priorities` card; `?subject_id=&topic=` contextual links consumed via `useRouteContextParams`.
- **Intelligent Mock Exam Simulator (Phase 8E–8E.2):**
  - 5 modes: `Full Syllabus`, `University Pattern` (multi-paper PYQ evidence + duplicate counting + `OR` notice), `Weakness Based`, `Survival Mock`, `Custom Exam`.
  - Immutable `MockExamQuestion` snapshots; `subject_id` uses `ON DELETE SET NULL` so deleting a subject preserves historical exams.
  - Server-authoritative UTC timer (`started_at`, `expires_at`, `server_time`) with lazy idempotent finalization on subsequent read/write access (no fake background scheduler claim), monotonic `revision_seq` autosave protection, post-expiry `409` rejection, row-level lock (`with_for_update()`) on PostgreSQL.
  - Strict active-exam answer privacy (`to_active_dict()` omits `correct_index`, `model_answer`, `explanation`, `rubric`, `source_reference`).
  - Optional negative marking with `score_floor_zero`, shortfall detection requiring explicit `confirm_adjusted`.
  - Distraction-free desktop/mobile exam workspace with non-repeating 5m/1m timer warnings, online/offline save state, 5-item palette legend (`Answered`, `Review`, `Ans+Rev`, `Left`, `Current`), optional student-initiated fullscreen toggle, Section-wise & Topic-wise breakdown, `Print / Save PDF`, and Dashboard `Mock Exams` card.
  - **Shared Semantic Evaluator (`academic_answer_evaluator.py`):** Question-intent detection (`list`, `define`, `compare`, `causal`, `explain`), general academic synonyms, real-prose vs keyword-stuffing detection, cross-entity property-swap & antonym checks (preserving valid negations and valid list answers).
- **AI Viva & Smart Revision:** Content-aware `evidence_selector.py` prioritizing explanatory notes over unsolved PYQs, SM-2 spaced repetition review history.
- **Study Planner & Streaming RAG AI Mentor:** Exam-day exclusion, Survival Mode, `PATCH` task completion checkboxes; SSE streaming AI Mentor (English/Hindi/Hinglish, KaTeX/Markdown, Stop/Retry/Continue Generating, offline fallback).
- **Blueprint UI & Micro-Animations:** Complete light/dark Blueprint drafting-paper design system across Landing, Login, Signup, and Dashboard.

## 3. Architecture & Technology Stack

- **Backend:** Python 3.14, Flask (app factory), SQLAlchemy, Flask-Migrate (Alembic), Flask-Login, PyMuPDF, scikit-learn (TF-IDF), optional ONNX MiniLM embeddings (`ENABLE_LOCAL_EMBEDDINGS`), optional `google-genai`.
- **Database:** PostgreSQL 17 (`psycopg` v3) in normal/integration use; in-memory/temp SQLite for fast unit tests and E2E server.
- **Frontend:** React 19, Vite 8, Tailwind CSS v4, Framer Motion 15 (`LazyMotion` + `domMax` — always use `m.*`), GSAP (landing storytelling), KaTeX, Vitest, Playwright.

## 4. Repository Directory Map

```text
AI-Study-Pal-V2-glass-v4/
├── backend/
│   ├── app/
│   │   ├── __init__.py          # Flask factory & blueprint mounts (/api/*)
│   │   ├── config.py            # Environment config (never commit .env)
│   │   ├── extensions.py        # db, migrate, login_manager, csrf
│   │   ├── models/              # User, Subject, StudyDocument, Syllabus, Pyq, Quiz, Mistake, Adaptive, MockExam*, Planner, Viva, Revision, Mentor
│   │   ├── routes/              # REST API blueprints under /api/* (incl. /api/mock-exams)
│   │   └── services/            # NLP, evidence selection, academic_answer_evaluator, mock_exam_engine, quiz, viva, adaptive, mistake, exam priority, planner, mentor, quota
│   ├── migrations/versions/     # 20 non-destructive Alembic migrations (head: 9c5e2b7f31a8)
│   └── tests/                   # Pytest unit, integration, 9-subject benchmark, PG17 concurrency, and e2e_server.py
├── frontend/
│   ├── e2e/                     # 7 Playwright specs × 4 projects = 32 tests
│   └── src/
│       ├── api/                 # API client (credentials: include, X-CSRFToken) + domain helpers (incl. mockExams.js)
│       ├── hooks/               # useRouteContextParams, useSyllabusTopicOptions
│       ├── components/          # Blueprint primitives, Dashboard, Exam (ExamPrioritiesSection, MockExamsSection), Adaptive, Mistake, Planner, Mentor, etc.
│       ├── pages/               # LandingPage, LoginPage, SignupPage, DashboardPage
│       └── test/                # 11 Vitest test files (35 tests)
├── .github/workflows/ci.yml     # CI checks only (no deployment actions)
├── AGENTS.md                    # Portable operating rules
├── CURRENT_STATUS.md            # Active checkpoint summary
├── AI_HANDOFF.md                # 1-minute orientation card
└── AI_PROJECT_HANDOFF.md        # This consolidated handoff document
```

## 5. Key Backend Services

| Service | Responsibility |
|---|---|
| `nlp_service.py` | Line-boundary-preserving syllabus unit/topic extraction, cross-page merging, sentence-safe chunking, TF-IDF similarity |
| `content_cleaner.py` | Academic PDF noise/header/footer cleaning and sentence integrity repair (Phase 8I.2/8I.2A) |
| `evidence_selector.py` | Content-aware passage ranking, strict topic isolation (`topic_matches_text`), conservative heading-section inheritance |
| `academic_fact_extractor.py` | Grounded subject-predicate/definition/comparison fact extraction from verified excerpts (Phase 8I.3) |
| `distractor_engine.py` | Concept-coherent, length-balanced MCQ distractor generation and quality filtering (Phase 8I.3/8I.3A) |
| `numerical_question_engine.py` | Deterministic numerical/formula MCQ generation from extracted quantitative facts (Phase 8I.3) |
| `academic_answer_evaluator.py` | Unified Viva & Mock semantic evaluator (intent, synonyms, earliest-entity clause attribution, cross-entity swap, antonyms, self-contradiction guard) |
| `math_answer_evaluator.py` | Deterministic numeric, fraction, unit-conversion, unordered set, formula, and symbolic polynomial grading (Phase 8I.4/8I.4A) |
| `mock_exam_engine.py` | Mock exam assembly, shortfall guard, server-authoritative UTC timer, grading & idempotent Mistake sync |
| `topic_matcher.py` | Canonical syllabus topic matching and similarity scoring |
| `weakness_engine.py` | Single authoritative `classify_mastery_status()` (`MIN_QUESTIONS_FOR_STRONG = 3`) |
| `quiz_generator.py` | Grounded offline MCQ generation (original display spelling, honest `Technical cloze` labels) |
| `mistake_service.py` | Mistake fingerprinting, occurrence tracking, retry grading, flashcard linking |
| `adaptive_learning.py` | Topic learning profiles, concept transfer classification, session composition & atomic grading |
| `exam_priority_engine.py` | Explainable exam ranking, PYQ deduplication/either-or/marks allocation, read-only time-budget preview |
| `planner_engine.py` | Study schedule builder with exam-day exclusion and Survival Mode (`<= 7` days) |
| `ai_quota.py` | Centralized Gemini consent & daily quota accounting (`50` user / `450` global) |

## 6. Frontend Modules & Navigation

- **Public:** `/` (`LandingPage`), `/login` (`LoginPage`), `/signup` (`SignupPage`).
- **Authenticated Dashboard (`/dashboard/*`):**
  - Overview: `Dashboard`
  - Library: `My Subjects`, `Study Materials`
  - Analysis: `Syllabus Analyzer`, `PYQ Analyzer`
  - Practice: `Practice & Quizzes`, `Adaptive Practice`, `Mistake Notebook`, **`Mock Exams`**, `AI Viva`, `Smart Revision`
  - Planning: `Exam Priorities`, `Study Planner`
  - Account: `AI Mentor`, `Settings`

## 7. Database Models & Migration History (16 Migrations — Head: `5e8f3c1b29d4`)

1. `1ee3dcae15d5` `users`
2. `d5533c2f2b7c` `subjects`
3. `f749fd514a0c` `study_documents`, `document_pages`
4. `9d803833041e` `syllabus_analyses`, `syllabus_topics`
5. `532120e8cebc` `pyq_analyses`, `pyq_questions`
6. `f1d77458e7f2` `quiz_question_bank`, `quiz_attempts`, `quiz_responses`
7. `a3fc2bec30e6` `topic_prerequisites`
8. `ff4c49f6fa2f` `study_plans`, `study_plan_tasks`
9. `aefe600f19ed` `viva_sessions`, `viva_turns`
10. `26e51d30fc83` `revision_cards`, `revision_logs`
11. `0c49e46262ce` user study preferences
12. `15a7c9e2b401` study tasks without assigned date
13. `2b8e4c7a9103` `mentor_conversations`, `mentor_messages`, `mentor_usage`
14. `3c9f1a8d42e7` `mistake_records`, `mistake_occurrences`, `mistake_retry_sessions` *(Phase 8B)*
15. `4d7e2b9a15c8` `adaptive_sessions`, `adaptive_session_items` *(Phase 8C)*
16. `5e8f3c1b29d4` `mock_exams`, `mock_exam_sections`, `mock_exam_questions`, `mock_exam_attempts`, `mock_exam_responses` *(Phase 8E)*

**Personal DB Migration Status:** `3c9f1a8d42e7` (Phase 8B), `4d7e2b9a15c8` (Phase 8C), and `5e8f3c1b29d4` (Phase 8E) have **NOT** yet been applied to the personal `ai_study_pal_v2` database.

## 8. API Overview (All Under `/api/*`)

- `/api/health` — Public health check
- `/api/auth/*` — `csrf-token`, `register`, `login`, `logout`, `me`
- `/api/subjects/*` — Subject CRUD
- `/api/documents/*` — Private PDF upload, list, delete
- `/api/syllabus/*` — Extract/edit topics & run coverage gap analysis
- `/api/pyq/*` — Multi-paper PYQ analysis & repeat clustering
- `/api/quizzes/*` — Quiz generation, submit, history
- `/api/mistakes/*` — Mistake Notebook CRUD, retries, backfill, flashcard conversion
- `/api/adaptive/*` — Profiles, recommendations, preview, sessions, submit, abandon
- `/api/exam-priority/*` — `GET /overview`, `GET /topics`, `POST /preview` (read-only)
- `/api/mock-exams/*` — `GET /`, `GET /pattern`, `POST /preview`, `POST /start`, `GET /attempts/<id>`, `PATCH /attempts/<id>/responses/<qid>`, `POST /attempts/<id>/submit`, `POST /attempts/<id>/abandon`
- `/api/readiness/overview?subject_id=<id>` — Read-only subject-level academic evidence aggregation (Phase 8F.1)
- `/api/planner/*`, `/api/viva/*`, `/api/revision/*`, `/api/mentor/*`, `/api/analytics/*`

## 9. Authentication, Security & Mock Exam Policy

- Session cookie + `X-CSRFToken` required on all `POST`/`PATCH`/`DELETE`.
- Ownership enforced by `user_id` on every resource query (return `404` otherwise).
- Active mock-exam API never exposes answer keys, model answers, rubrics, or explanations.
- Only **wrong objective MCQs** from submitted/expired mock exams sync idempotently into Mistake Notebook; uncertain offline descriptive grades are **never** auto-logged as confirmed mistakes, and abandoned exams never affect mastery.
- Never read, print, or commit `backend/.env`, `backend/instance/uploads/`, or database dumps.

## 10. Verified Test Results (Phase 8J.3 Final Release Verification)

- **Backend pytest (`pytest -q`):** **`272 passed, 10 skipped, 3 warnings`** in `111.88s` (`10` skipped are opt-in PostgreSQL integration tests when `STUDY_PAL_TEST_POSTGRES_URL` is unset).
- **Disposable PostgreSQL 17 (`scripts/run-pg17-tests.ps1`):** **`10 passed` in `11.97s`** (includes reversible `a4d8f2c1b9e7` migration).
- **Frontend ESLint / Vitest / Build:** `0` errors / `22/22` files (`90/90` tests, `16.86s`) / `1.55s`.
- **Playwright E2E (`npx playwright test`, 4 projects × 17 specs):** **`89 passed, 3 skipped` (`12.6m`)** (`3` intentional skips on non-`desktop-dark` copies of the `320px–1920px` responsive sweep).
- **Redacted Gitleaks Scan:** `backend/app` and `backend/migrations`: `0` leaks found.

## 11. Windows Development & Testing Commands

```powershell
# Backend pytest
Push-Location backend; & "..\..\AI-Study-Pal-V2\backend\venv\Scripts\pytest.exe" -q; Pop-Location

# Frontend checks
Push-Location frontend; npm run lint; npm test; npm run build; Pop-Location

# Playwright E2E (all 7 specs × 4 projects = 32 tests)
$env:E2E_PYTHON = "C:\Users\Ansh Kumar\Desktop\AI STUDY PAL\AI-Study-Pal-V2\backend\venv\Scripts\python.exe"
$env:E2E_BROWSER_PATH = "C:\Program Files\Google\Chrome\Application\chrome.exe"
Push-Location frontend; npx playwright test; Pop-Location
```

## 12. Remaining Limitations & Next Step

- **Evaluation Edge Cases (`REMAINING_FAILURES.csv`):** Brief partial definitions can still score slightly above narrow partial bands (`[20]` BCNF `8.1`, `[36]` Binary Search `8.8`, `[76]` ARP `7.2`); TF-IDF fallback under-scores lexical-gap paraphrases (`[84]` `6.6`, `[86]` `2.1`, `[97]` `5.8`, `[H09]` `5.7`, `[H21]` `2.4`); holdout `[H02]` (`RISC vs CISC` acronym-expanded paraphrase) and `[H06]` (`LL(1) vs LR(1)` swap with few exclusive tokens) remain out-of-band.
- **Offline heuristics:** `academic_answer_evaluator.py` is deterministic and conservative; it is not a substitute for human or consented LLM grading on complex multi-step proofs.
- **No background scheduler:** Expired mock exam attempts finalize lazily and idempotently on subsequent read/write access using server UTC timestamps.
- **Internal choices (`OR`):** Supported end-to-end in `MockExamsSection.jsx` and `mock_exam_engine.py` for `university_pattern` descriptive pairs (draft-preserving switching, refresh resume, and single-option grading); multi-choice (>2) OR groups remain a future enhancement.
- **Completed in Phase 8J–8J.3:** Ephemeral Guest Demo (`a4d8f2c1b9e7`), GSAP `EntrySelectionModal`, 3 seeded courses, server-enforced quotas + separate `100`/day `guest_global` Gemini budget, `cleanup-guests` CLI + `scripts/cleanup-guests.ps1` scheduling helper, and verified personal `ai_study_pal_v2` migration.
- **Next planned step:** Configure real operator contact details on `/privacy` and `/terms` before public deployment, and schedule `.\scripts\cleanup-guests.ps1` every 30 minutes in production.
