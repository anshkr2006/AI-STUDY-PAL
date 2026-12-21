# AI Study Pal V2 — Consolidated Project Handoff

> **Purpose:** Portable, self-contained technical handoff so any new AI coding assistant or developer can understand and continue **AI Study Pal V2** immediately without prior chat history.  
> **Last Updated:** 2026-12-21  
> **Repository:** `https://github.com/anshkr2006/AI-STUDY-PAL`  
> **Active Branch:** `feature/exam-priority-engine` (branched from `feature/adaptive-learning-engine` @ `dcfb3c4`)  
> **Latest Verified Alembic Head:** `4d7e2b9a15c8` (Phase 8D adds zero schema migrations)

---

## 1. Project Purpose & Differentiators

**AI Study Pal V2** is an offline-first, evidence-grounded academic preparation web app built for university exam prep. Unlike generic LLM wrappers:
- Core NLP, syllabus gap analysis, PYQ deduplication, weakness/mastery tracking, adaptive practice, Mistake Notebook, Exam Priority Engine, SM-2 Smart Revision, Study Planner, and offline AI Viva **work fully offline with zero API calls**.
- External AI (Gemini via `GEMINI_API_KEY`) is **strictly opt-in** via explicit `external_ai_consent` and centralized quota enforcement (`50` user/day, `450` global/day).
- Uploaded PDF text is treated as untrusted data; answers and questions are grounded in actual extracted passages with document title and page citations.

## 2. Current Implemented Features

- **Auth & Security:** Session cookie auth, CSRF (`X-CSRFToken`), strict `user_id` ownership checks (returns `404` for unowned resources), rate limiting, private PDF storage (`backend/instance/uploads/`, Git-ignored).
- **Subjects & Materials:** Subject CRUD, private PDF upload (PyMuPDF page-level extraction), category tagging (`notes`, `syllabus`, `pyq`), deformable SVG `TaffyUploadButton` with real XHR upload percentages.
- **Syllabus Analyzer:** Unit/topic boundary extraction (fixed in Phase 8C.2 to preserve line-delimited topics while keeping numeric terms like `8085`, `Excess-3`, `BCNF`, `RAID 5`, `4-bit adder`), editable topic lists, notes coverage gap analysis.
- **PYQ Analyzer:** Multi-paper upload, question extraction, deduplication by `document_id`, either/or alternative handling, unknown marks preserved as `None`, repeat-group clustering.
- **Practice & Quizzes / Adaptive Practice:** PDF-only offline MCQ generation (zero manual bank required), canonical topic matching, answer privacy on active items, concept transfer classification, auto-resume after reload.
- **Intelligent Mistake Notebook (Phase 8B/8B.1):** Deduplicated mistake records, retry sessions, repeated-mistake tracking, one-click Smart Revision flashcard conversion, Dashboard summary.
- **Intelligent Exam Priority Engine (Phase 8D/8D.1):** Explainable topic ranking combining PYQ importance, learning gap, preparation gap, and staleness; labeled preview exam configuration (`Subject`, `Exam date`, `Daily study hours`, `Revision reserve`, `Max exam marks`, `Target marks`); read-only time-budget preview; Survival Mode (`days_remaining <= 7`, exam day excluded); Dashboard `Your Exam Priorities` card; contextual links passing `?subject_id=&topic=`.
- **AI Viva & Smart Revision:** Content-aware `evidence_selector.py` prioritizing explanatory notes over unsolved PYQs, SM-2 spaced repetition review history.
- **Study Planner:** Task scheduling with exam-day exclusion, Survival Mode, daily capacity enforcement, task completion checkboxes persisted via `PATCH`, Dashboard progress sync.
- **Streaming RAG AI Mentor:** SSE streaming, English/Hindi/Hinglish, KaTeX/Markdown, Stop/Retry/Continue Generating, conversation persistence, offline fallback.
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
│   │   ├── models/              # User, Subject, StudyDocument, Syllabus, Pyq, Quiz, Mistake, Adaptive, Planner, Viva, Revision, Mentor
│   │   ├── routes/              # REST API blueprints under /api/*
│   │   └── services/            # NLP, evidence selection, quiz, viva, adaptive, mistake, exam priority, planner, mentor, quota
│   ├── migrations/versions/     # 15 non-destructive Alembic migrations (head: 4d7e2b9a15c8)
│   └── tests/                   # Pytest unit, integration, PG17, and e2e_server.py
├── frontend/
│   ├── e2e/                     # 6 Playwright specs × 4 projects = 28 tests
│   └── src/
│       ├── api/                 # API client (credentials: include, X-CSRFToken) + domain helpers
│       ├── components/          # Blueprint primitives, Dashboard, Exam, Adaptive, Mistake, Planner, Mentor, etc.
│       ├── pages/               # LandingPage, LoginPage, SignupPage, DashboardPage
│       └── test/                # 9 Vitest test files (30 tests)
├── .github/workflows/ci.yml     # CI checks only (no deployment actions)
├── AGENTS.md                    # Portable operating rules
├── CURRENT_STATUS.md            # Active checkpoint summary
├── AI_HANDOFF.md                # 1-minute orientation card
└── AI_PROJECT_HANDOFF.md        # This consolidated handoff document
```

## 5. Key Backend Services

| Service | Responsibility |
|---|---|
| `nlp_service.py` | Line-boundary-preserving syllabus unit/topic extraction, chunking, TF-IDF similarity |
| `evidence_selector.py` | Content-aware passage ranking prioritizing explanatory notes over unsolved PYQs/metadata |
| `topic_matcher.py` | Canonical syllabus topic matching and similarity scoring |
| `weakness_engine.py` | Single authoritative `classify_mastery_status()` (`MIN_QUESTIONS_FOR_STRONG = 3`) |
| `quiz_generator.py` | Grounded offline MCQ generation + validation |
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
  - Practice: `Practice & Quizzes`, `Adaptive Practice`, `Mistake Notebook`, `AI Viva`, `Smart Revision`
  - Planning: `Exam Priorities`, `Study Planner`
  - Account: `AI Mentor`, `Settings`

## 7. Database Models & Migration History

15 Alembic migrations (head: `4d7e2b9a15c8`):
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

**Personal DB Migration Status:** `3c9f1a8d42e7` and `4d7e2b9a15c8` have **NOT** yet been applied to the personal `ai_study_pal_v2` database. Phase 8D requires zero new migrations.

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
- `/api/planner/*` — Generate plan, list plans, `PATCH` task completion
- `/api/viva/*`, `/api/revision/*`, `/api/mentor/*`, `/api/analytics/*`

## 9. Authentication & Security Conventions

- Session cookie + `X-CSRFToken` required on all `POST`/`PATCH`/`DELETE`.
- Ownership enforced by `user_id` on every resource query (return `404` otherwise).
- No passwords, API keys, or session tokens in `localStorage` or Git.
- Never read, print, or commit `backend/.env`, `backend/instance/uploads/`, or database dumps.

## 10. Academic Scoring Formulas & Honest Limitations

- **Mastery Classification (`weakness_engine.py`):** Single source of truth (`MIN_QUESTIONS_FOR_STRONG = 3`).
- **Adaptive Priority (`adaptive_learning.py`):** `0.30*weakness*conf + 0.25*repeated + 0.15*trend + 0.12*staleness + 0.10*revision_due + 0.08*exposure`.
- **Exam Priority (`exam_priority_engine.py`):**
  - When PYQ papers exist: `0.35*pyq_importance + 0.35*learning_gap + 0.20*preparation_gap + 0.10*staleness`.
  - When **no** PYQs exist for the subject: weights are re-normalized across `learning_gap` (`0.35/0.65`), `preparation_gap` (`0.20/0.65`), and `staleness` (`0.10/0.65`), flagged transparently with `pyq_available: false`.
  - **Combined independent accuracy** merges `quiz_correct + adaptive_independent_correct` over `quiz_total + adaptive_independent_total`.
  - **No double-counting:** `learning_comp = max(weakness_part, mistake_part)` (removed Phase 8D `+0.20` overlap bonus).
  - **Tiers:** `revision_ready` (`strong` + non-stale + `0` unresolved mistakes), `critical` (`>= 0.60` or `weak` with `>= 2` distinct papers), `high` (`>= 0.42`), `medium` (`>= 0.24`), `low` (`< 0.24`).
  - **Honest limitations:** Heuristic scores are **never** probabilities of exam appearance; `PyqQuestion` stores a single `topic_name` per existing schema; offline MCQ cloze blanking can occasionally select prepositions or truncated stems on short/sparse notes and honestly returns `[]` on insufficient topic overlap.

## 11. Blueprint Design Tokens & Preserved Micro-Animations

- **Light:** Primary `#073DF3`, Background `#F7F9FF`, Surface `#FFFFFF`, Heading `#101114`, Secondary `#526078`, Accent Orange `#FF6838`, Border `#DCE3F0`.
- **Dark:** Background `#080D1C`, Surface `#111A30`, Elevated `#16213B`, Primary `#5278FF`, Heading `#F5F7FF`, Secondary `#A5B4CF`, Accent Orange `#FF895E`.
- **Must Preserve:** `DayNightToggle`, `EyeFollow` (landing-only), `DynamicIslandNav`, `NewtonCradleLoader`, `TaffyUploadButton` (live XHR `%`), `BlueprintIntro`, `BlueprintFlashcardStack`.

## 12. Windows Development & Testing Commands

```powershell
# Sibling Python venv (do not expect backend/venv inside this folder)
$PY = "..\AI-Study-Pal-V2\backend\venv\Scripts\python.exe"
$PYTEST = "..\AI-Study-Pal-V2\backend\venv\Scripts\pytest.exe"

# Backend pytest (140 passed, 5 skipped on Phase 8D.1)
Push-Location backend; & "..\..\AI-Study-Pal-V2\backend\venv\Scripts\pytest.exe" -q; Pop-Location

# Frontend checks (ESLint 0, Vitest 9/9 30/30, Vite build OK)
Push-Location frontend; npm run lint; npm test; npm run build; Pop-Location

# Playwright E2E (28/28 passed across desktop/mobile × light/dark)
$env:E2E_PYTHON = "C:\Users\Ansh Kumar\Desktop\AI STUDY PAL\AI-Study-Pal-V2\backend\venv\Scripts\python.exe"
$env:E2E_BROWSER_PATH = "C:\Program Files\Google\Chrome\Application\chrome.exe"
Push-Location frontend; npx playwright test; Pop-Location
```

## 13. Git Branch Lineage

- `main` (`2ac350d`) — baseline
- `v2-development` (`fe0c167`) — V2 core
- `feature/ai-mentor` (`9b21915`) — Phase 5 / 5.2
- `feature/academic-quality` (`d23004d`) — Phase 6 / 6.1
- `feature/premium-microinteractions` (`df569a8`) — Phase 7A / 7A.1
- `feature/taffy-upload` (`d22db78`) — Phase 7B.1
- `feature/academic-source-intelligence` (`21fb8ef`) — Phase 7B.2
- `feature/blueprint-experience` (`4db8ed8`) → `feature/blueprint-workspace` (`8cff2c0`) → `feature/blueprint-polish` (`fb7f8a3`) — Phase 7C–7E.2
- `feature/phase8a-academic-engine` (`2edcaa0`) — Phase 8A / 8A.1
- `feature/intelligent-mistake-notebook` (`8541aab`) — Phase 8B / 8B.1
- `feature/adaptive-learning-engine` (`dcfb3c4`) — Phase 8B.2 / 8C / 8C.1
- `feature/exam-priority-engine` (**active**, Phase 8C.2 + 8D + 8D.1)

## 14. Important Historical Defects Fixed (Phase 8C.2–8D.1)

1. `nlp_service.flush_summary()` flattened newlines, merging adjacent topics → fixed to join only genuine wrapped continuations while preserving numeric terms.
2. `exam_priority_engine.py` imported nonexistent `app.models.pyq_analysis` and used wrong field names → fixed in `a2f80b4` (`app.models.pyq`, `exam_year`, `repeat_group_id`, `topic_name`).
3. `exam_priority_engine.py` ignored `adaptive_independent_correct` when `quiz_total > 0` → fixed to compute combined independent accuracy.
4. `exam_priority_engine.py` double-counted single quiz mistakes via `+0.20` overlap bonus → fixed to `max(weakness_part, mistake_part)`.
5. Missing PYQs unfairly suppressed priority under 35% zero weight → fixed to re-normalize over active weights when `total_papers == 0`.
6. Exam config numeric inputs lacked visible labels and marks fields → added `htmlFor` visible labels with units, `total_marks`, `target_marks`, client-side validation, temporary-preview notice, and `?subject_id=&topic=` contextual links.
7. Phase 8D PDF `Unit 1: Semiconductor Memories / Moore and Mealy Machines` and mobile `"Set exam date for budget"` were confirmed as synthetic capture-script fixture / unmount-reset behavior, not extraction bugs.

## 15. Verified Test Results (Phase 8D.2 Final)

- **Backend pytest:** `144 passed, 5 skipped` (includes `test_phase8d2_quality.py` `4/4` covering preposition rejection, original spelling preservation, heading-based context inheritance, adjacent-topic isolation, and 6-subject PDF-only invariants)
- **Isolated PostgreSQL 17.12 (`study_pal_test_phase8d2`, `psycopg` v3):** `5 passed in 7.21s`
- **Frontend ESLint:** `0` errors
- **Frontend Vitest:** `10/10` files, `33/33` tests passed (`12.12s`, includes `route-context-params.test.jsx` `3/3`)
- **Frontend build:** Passed in `2.99s` (`useRouteContextParams` `0.49 kB`, `ExamPrioritiesSection` `17.34 kB` / `5.43 kB` gzip)
- **Responsive overflow audit (`320–1920px` × light/dark):** `16/16 OK` (`overflowIssues: []`)
- **Playwright E2E (all 6 specs × 4 projects):** `28 passed in 7.1m` (`desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light`)
- **6-Subject PDF-Only Offline MCQ Benchmark (Phase 8D.2):**
  - `Digital Electronics` (`RAM - Static and Dynamic`): `2` MCQs (`transistors`, `processor`) — zero truncated stems
  - `DBMS` (`Normalization`, prev `[]`): `2` MCQs (`indivisible`, `functional`) via heading-section inheritance
  - `Operating Systems` (`Deadlocks`): `[]` — honest insufficient-evidence abstention on 4-sentence sparse fixture
  - `Computer Networks` (`TCP and UDP`): `2` MCQs (`connection`, `connectionless`)
  - `Data Structures` (`Binary Search`): `2` MCQs (`sorted`, `comparison`) — fixed `"against"` & `"remain"`
  - `Thermodynamics` (`Carnot Cycle and Entropy`): `2` MCQs (`isothermal`, `efficiency`, options `spontaneous`/`Irreversible`) — fixed `"processe"` & `"spontaneou"`

## 16. Remaining Roadmap & Next Session Instructions

- **Do NOT start Phase 8E until explicitly requested.**
- Apply pending migrations `3c9f1a8d42e7` and `4d7e2b9a15c8` to personal `ai_study_pal_v2` **only** after a verified backup and explicit user confirmation.
- Candidate next major feature: **Phase 8E** (explicitly requested in next session).
- Optional near-term polish: enrich OS `Deadlocks` distractor compatibility for very short 4-sentence notes, and optionally consolidate verified branches on GitHub when requested.
- **For the next AI assistant:** Read `AGENTS.md`, `AI_HANDOFF.md`, `CURRENT_STATUS.md`, and this file; verify `git status -s` and `git branch --show-current`; never expose `.env` or touch `ai_study_pal_v2` without explicit permission; always update `CURRENT_STATUS.md` and `AI_HANDOFF.md` at session end.
