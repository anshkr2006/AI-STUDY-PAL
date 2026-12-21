# AI Study Pal V2 — Current Status

> **Last Updated:** 2026-12-21  
> **Active Branch:** `feature/exam-priority-engine` (local, not pushed)  
> **Base Branch:** `feature/adaptive-learning-engine` (`dcfb3c4`, pushed to GitHub)  
> **Latest Completed Phase:** **Phase 8C.2 + Phase 8D — Academic Quality Corrections & Intelligent Exam Priority Engine** (`nlp_service.py` line-boundary segmentation fix, distractor locality & mobile Adaptive header compaction, `exam_priority_engine.py`, `/api/exam-priority/*` API, Blueprint `ExamPrioritiesSection.jsx`, Dashboard `Your Exam Priorities` card, 9-page `AI_Study_Pal_Phase8D_Exam_Intelligence.pdf`)  
> **Personal PostgreSQL Note:** Migrations `3c9f1a8d42e7` and `4d7e2b9a15c8` have **NOT** been applied to the personal `ai_study_pal_v2` database (Phase 8D adds zero new migrations).

## 1. Latest Completed Features (Phase 8B.2 + 8C)

- **Phase 8B.2 (`f4508c7`):** Mobile retry auto-scroll + keyboard focus (`scroll-mt-20`, `prefers-reduced-motion`), balanced 5-card mobile stat grid (`col-span-2 sm:col-span-1`), shared `openDashboardSection` helper (`connected-workflow.spec.js` now passes on `mobile-dark`!), confirmed CPU Scheduling/DRAM mismatch originated strictly from synthetic `capture_phase8b1.mjs` script.
- **Database Schema & Reversible Migration (`4d7e2b9a15c8`):** Added `AdaptiveSession` and `AdaptiveSessionItem` (`down_revision = "3c9f1a8d42e7"`), verified `upgrade → downgrade → re-upgrade` on both isolated SQLite and disposable **PostgreSQL 17.12** (`study_pal_test_phase8c`, `psycopg` v3).
- **Explainable Priority & Adaptive Engine (`backend/app/services/adaptive_learning.py`):** Per-user/subject/canonical-topic profile reusing `classify_mastery_status()` (single source of truth), normalized `[0,1]` heuristic formula (`0.30*weakness*conf + 0.25*repeated + 0.15*trend + 0.12*staleness + 0.10*revision_due + 0.08*exposure`), stability-preserving difficulty recommendations (`diagnostic`, `foundational`, `conceptual`, `concept_transfer`, `application`, `retention`), concept transfer deduplication (exact fingerprint + Jaccard ≥ 0.80), strict active-payload answer privacy, and concurrency-safe submission (`populate_existing().with_for_update()`).
- **REST API (`backend/app/routes/adaptive.py`):** `/api/adaptive/{profiles,recommendations,preview,sessions,sessions/<id>,sessions/<id>/submit,sessions/<id>/abandon}`. Incorrect adaptive answers sync cleanly to Mistake Notebook; abandoned sessions never count as failed quizzes.
- **Blueprint Frontend UI:** `AdaptivePracticeSection.jsx` at `/dashboard/adaptive` (under `Practice`), auto-resume after reload, distraction-free active session, completed summary with topic breakdown & answer review, compact Dashboard `Your Personalized Practice` entry point.
- **Evidence PDF (outside Git in `C:\Users\Ansh Kumar\Downloads\`):** `AI_Study_Pal_Phase8C_Adaptive_Learning.pdf` (`12` pages, `1,091,438` bytes, visually inspected).

## 2. Latest Verified Test Results (Phase 8C)

- **Backend pytest:** `132 passed, 5 skipped in 43.52s` (includes 7-profile 6-subject benchmark in `test_adaptive_learning.py`).
- **Isolated PostgreSQL 17.12 (`4d7e2b9a15c8`):** **`5/5 passed in 7.65s`**.
- **Frontend ESLint (`npm run lint`):** Passed (`0` errors).
- **Frontend Vitest (`npm test`):** **`8/8` files, `27/27` tests passed (`4.72s`)**.
- **Frontend Build (`npm run build`):** Passed (`1.25s`, `AdaptivePracticeSection` `18.17 kB` / `5.28 kB` gzip).
- **Responsive Overflow Audit (`320`–`1920px` × light/dark):** **`16/16 OK` (`overflowIssues: []`)**.
- **Playwright E2E:**
  - `adaptive-practice.spec.js`: **`4/4` passed** (`37.6s`)
  - `mistake-notebook.spec.js`: **`4/4` passed**
  - `connected-workflow.spec.js`: **`desktop-light` (`28.0s`) & `mobile-dark` (`27.3s`) passed**

## 3. Prior Completed Features (Phase 7D Summary)

- **Landing & Intro Polish (`d146dd6`):** Eliminated double-loading flash on first-time `/` visits (`PageFallback` matches Blueprint royal blue `#073DF3`), upgraded dimensional 3D paper thickness/binder clip/orange tab/annotations in `BlueprintFlashcardStack`, aligned `BlueprintIntro` wireframe geometry, synced `index.html` pre-paint theme colors (`#080d1c` / `#f7f9ff`).
- **Shared Blueprint Design System (`5bfd22e`):** Updated `index.css` semantic tokens to the Blueprint palette (light `#F7F9FF` / `#FFFFFF` / `#073DF3` / `#FF6838`; dark `#080D1C` / `#111A30` / `#5278FF` / `#FF895E`), replaced purple orbs in `AmbientMesh` with calm dotted drafting paper, added `BlueprintPrimitives.jsx`.
- **Login & Signup Redesign (`85f022a`):** 48/52 desktop split Blueprint auth layout with cobalt left illustration panels, `EyeFollow`, `DayNightToggle`, mobile form-first banner, high-contrast alerts, and preserved `#login-email`, `#login-password`, `"Sign in to your account"`, `"Create your student account"`.
- **Dashboard Shell & Navigation (`6af409c`):** Collapsible persisted Blueprint sidebar (`244px` / `72px`, `localStorage`), grouped navigation (`Overview`, `Library`, `Analysis`, `Practice`, `Planning`, `Account`), active spring indicator, initials footer + logout, Blueprint topbar, accessible mobile drawer.
- **Dashboard Overview (`bc8160c` + smart UP NEXT fallback fix):** Dynamic local-time greeting, cobalt drafting-grid `UP NEXT` panel with progress-aware fallbacks, metric row with SVG coverage ring & progress bars, empty-account 4-step checklist, subject progress, quiz trends, weak/strong mastery (`MIN_QUESTIONS_FOR_STRONG = 3`).
- **Internal Module Migration (`7a4e3a2`):** Migrated all internal modules & shared primitives off legacy purple/indigo accents; fixed light-mode contrast on `VivaSection`, `RevisionSection`, and `QuizzesSection`. Preserved `TaffyUploadButton` and all 5 micro-animations intact.
- **Visual Evidence (outside Git in `C:\Users\Ansh Kumar\Downloads\`):**
  - `AI_Study_Pal_Phase7D_Complete_Blueprint.pdf` (`27` pages, `2.18 MB`)
  - `AI_Study_Pal_Phase7D_Desktop.webm` (`9.44 MB`)
  - `AI_Study_Pal_Phase7D_Mobile.webm` (`0.77 MB`)

## 2. Latest Verified Test Results

- **Backend pytest (no backend changes since `8d6d669`):** `113 passed, 3 skipped in 27.75s`.
- **Isolated PostgreSQL 17 integration:** Last passed `3/3` in `3.80s` on `d23004d` (zero schema changes since).
- **Frontend ESLint (`npm run lint`):** Passed (`0` errors).
- **Frontend Vitest (`npm test`):** `5/5` files, `14/14` tests passed (includes `blueprint.test.jsx` & `blueprint-workspace.test.jsx`).
- **Frontend Production Build (`npm run build`):** Passed.
- **Playwright E2E (`academic-workflows.spec.js` + `ai-mentor.spec.js` across all 4 projects):** `8 passed (2.4m)`.
- **Responsive Overflow Matrix (`320`–`1920` × light/dark):** `16/16 OK`.

## 3. Known Issues & Honest Limitations (Phase 8A Backlog)

1. Offline quiz generation uses syllabus metadata and unrelated topic lists.
2. Gray Code quizzes can include unrelated EPROM questions.
3. Viva evidence mixes SRAM with K-Maps and Adders on single-page PDFs.
4. Missing-concept feedback includes irrelevant terms from neighboring passages.
5. Comparative flashcards sometimes explain only one side.
6. Generic context-dependent flashcards still appear occasionally.
7. Offline AI Mentor retrieval includes unrelated PYQ passages ahead of explanatory notes.
8. Weighted syllabus coverage formula requires an independent audit.
9. Transitional light-mode `.text-white` / `.bg-slate-900` rules remain in `frontend/src/index.css` as safety nets (explicitly excluding `.bp-on-primary`, `.bp-cobalt-panel *`, and `.bp-cta-capsule`).
10. `TaffyUploadButton` intentionally retains its signature violet-indigo idle gradient to preserve its verified SVG membrane animations untouched.

### Survival Mode Behavior Note
- `backend/app/services/planner_engine.py:38` intentionally auto-activates Survival Mode when `days_remaining <= 7` (`effective_survival = survival_mode or (days_remaining <= 7)`). Exams > 7 prep days out generate standard schedules without Survival Mode.

## 4. Exact Next Development Step

1. Review `AI_Study_Pal_Phase7D_Complete_Blueprint.pdf` and Desktop/Mobile WebM videos in Downloads.
2. When explicitly approved by the user, run a secret scan and push `feature/taffy-upload`, `feature/academic-source-intelligence`, `feature/blueprint-experience`, and `feature/blueprint-workspace` to GitHub.
3. Gradually retire the remaining transitional light-mode rules in `frontend/src/index.css`.
