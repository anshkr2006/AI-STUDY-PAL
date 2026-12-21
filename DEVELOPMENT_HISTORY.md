# AI Study Pal V2 — Development History

## Branch Lineage (Key Milestones)

| Phase | Branch | Key Commit | Summary |
|---|---|---|---|
| V2 Foundation & Auth | `v2-development` | `fe0c167` | Flask factory, PostgreSQL, auth/CSRF, subjects, materials, scroll-animated landing page |
| Core Correctness & Testing | `fix/core-correctness` | `854419f` | Private PDF cleanup retry, testing infrastructure, Playwright baseline |
| Academic Intelligence | `feature/academic-intelligence` / `fix/academic-reliability` | `a1d33d8` / `44dcff4` | Phase 3 & 3.1 benchmarks and reliability regression tests |
| Semantic & Neural Embeddings | `feature/semantic-intelligence` / `feature/neural-embeddings` | `e66f9d0` / `c6504b0` | Optional local ONNX MiniLM semantic embeddings & benchmark docs |
| Glassmorphism UI Redesign | `feature/premium-ui-redesign` / `feature/glassmorphism-ui` | `fdca76d` / `959c09e` | Dark/light design tokens, glass surfaces, ambient mesh, light modals |
| **Phase 5 & 5.2 — AI Mentor** | `feature/ai-mentor` | `9b21915` *(pushed)* | Gemini SDK integration (`gemini-3.5-flash-lite`), SSE streaming, RAG context, multi-turn history, stop/retry/continue, Markdown/KaTeX, quotas |
| **Phase 6 & 6.1 — Academic Quality** | `feature/academic-quality` | `d23004d` *(pushed)* | `topic_matcher.py`, centralized `ai_quota.py` (50/450), Viva/Quiz/Revision Gemini opt-in, PYQ disambiguation, Planner exam-day exclusion, Syllabus accordions, theme contrast fixes, syllabus list-number cleanup, Mentor source labels |
| **Phase 7A — Micro-Interactions** | `feature/premium-microinteractions` | `b003549` | `DayNightToggle`, `NewtonCradleLoader`, `EyeFollow`, `DynamicIslandNav` |
| **Phase 7A.1 — Polish & Mastery Unification** | `feature/premium-microinteractions` | `df569a8` *(pushed)* | Pre-paint dark background CSS fix (zero white flash), Dynamic Island elastic breathing, light-mode eye outline, unified `classify_mastery_status`, deterministic E2E login selector fix |
| **Phase 7B.1 — Taffy Upload Button** | `feature/taffy-upload` | `d22db78` *(local)* | Deformable SVG Bézier membrane `TaffyUploadButton` integrated into `UploadDocumentModal` |
| **Phase 7B.2 — Source Intelligence & Mobile Composer** | `feature/academic-source-intelligence` | `3e38ae6` *(local, current)* | Centralized content-aware `evidence_selector.py` wired into Viva & Smart Revision, mobile AI Mentor composer placeholder fix, 16 unseen-subject regression tests |

## Notable Bugs Discovered & Fixed

1. **Deprecated Gemini model (`gemini-2.5-flash` → 404):** Switched configurable default `GEMINI_MODEL` to `gemini-3.5-flash-lite`.
2. **AI Mentor follow-up stream interruption:** Fixed multi-turn serialization, DB session handling during SSE streaming, and incorrect fallback badge on failed responses (`feature/ai-mentor`).
3. **Syllabus topic list numbering leaked into names (`RAM - Static and Dynamic 5`):** Fixed boundary stripping while preserving real numerical terms (`8085`, `Excess-3`, `3NF`, `IPv4`, `RAID 5`) in `nlp_service.py` (Phase 6.1).
4. **Mastery classification mismatch (Dashboard `Strong` vs Weakness `Developing` for 1/1 = 100%):** Extracted shared `classify_mastery_status(accuracy_percent, total_questions)` with `MIN_QUESTIONS_FOR_STRONG = 3` in `weakness_engine.py`, reused in `analytics.py`, and updated `AnalyticsOverview.jsx` copy (`e34acbf`).
5. **Pre-mount white flash on dark reload:** Added synchronous `<style>` theme background colors (`#070a14` dark, `#eef2ff` light) in `frontend/index.html` before the theme-init script (`96764b8`).
6. **Light-mode transitional `.bg-slate-900` / `.text-white` overrides:** Turned `EyeFollow` pupils white (`b003549`) and `TaffyUploadButton` text dark (`d22db78`) in light mode. Fixed with explicit inline colors (`#0f172a` for pupils, `#ffffff` for Taffy text).
7. **Signup-to-login Playwright transition race:** Both `/signup` and `/login` share `label="Email address"`; updated `academic-workflows.spec.js` and `ai-mentor.spec.js` to wait for `"Sign in to your account"` heading and target `#login-email` / `#login-password` (`df569a8`).
8. **Upload modal reset cancelling Taffy success state:** Refreshing `subjects` in `MaterialsSection.fetchAll()` after upload created a new array reference, re-running the modal reset `useEffect`. Changed reset to fire only when `isOpen` transitions to `true`, with a separate default-subject selector effect (`d22db78`).
9. **Viva citing PYQs & Smart Revision revealing PYQ questions:** `viva.py` and `revision.py` did not pass `doc.category`, and `sm2.py` didn't filter period-ended exam imperatives. Resolved with centralized content-aware `evidence_selector.py` (`b52897f`).
10. **Mobile AI Mentor placeholder clipping:** `rows={1}` + inline `scrollHeight` ignored wrapped 2-line placeholder text when `draft === ""`. Fixed with `rows={2}`, `min-h-[60px] sm:min-h-[48px]`, and clearing inline `style.height` when empty (`a552648`).

## Key Architectural Decisions

- **Local-first core, opt-in Gemini:** External AI is strictly behind `external_ai_consent` and centralized daily quotas (`ai_quota.py`: `50` user / `450` global).
- **Content-aware evidence selection:** Passage classification checks actual text structure rather than trusting filenames or category labels alone.
- **Single mastery rule:** `MIN_QUESTIONS_FOR_STRONG = 3` is defined once in `weakness_engine.py` and reused by both Weakness Detection and Dashboard Analytics.
- **Real XHR upload progress:** `TaffyUploadButton` wraps the existing `uploadDocument` `XMLHttpRequest` transport without altering validation or adding artificial delays.
- **GPU-composited / `LazyMotion` animations:** App uses `domMax` via `LazyMotion` and `<MotionConfig reducedMotion="user">`; components always use `m.*` (not `motion.*`).
- **Safety backup branches:** Local `backup-*` branches are kept strictly local and never pushed to GitHub.


## Phase 8B — Intelligent Mistake Notebook (2026-12-21, `feature/intelligent-mistake-notebook`)

- Added persistent `MistakeRecord`, `MistakeOccurrence`, and `MistakeRetrySession` models with reversible Alembic migration `3c9f1a8d42e7` (`down_revision = "2b8e4c7a9103"`), verified `upgrade -> downgrade -> upgrade` on isolated SQLite only.
- Added `backend/app/services/mistake_service.py`: negation/number/operator-preserving fingerprinting, transactional quiz extraction, server-controlled retry (shuffled options, no answer leakage), `unresolved -> improving -> resolved` (2 consecutive correct retries) with automatic reopen on incorrect retry/miss, duplicate-safe Smart Revision flashcard conversion, and explicit dry-run `backfill_historical_mistakes`.
- Added `/api/mistakes` Blueprint API with ownership (`404`) and CSRF checks; wired into `quizzes.py`, `analytics.py`, and explicit SQLite cascade cleanup in `subjects.py`.
- Added Blueprint `MistakeNotebookSection.jsx` (`/dashboard/mistakes`), quiz post-submit saved banner, and dashboard overview integration.
- Verified: backend `126 passed, 3 skipped`, ESLint `0` errors, Vitest `18/18`, build OK, Playwright `mistake-notebook.spec.js` (desktop-light, mobile-dark, mobile-light), `connected-workflow.spec.js`, `academic-workflows.spec.js`, `ai-mentor.spec.js` all passing. Evidence PDF: `AI_Study_Pal_Phase8B_Mistake_Notebook.pdf` (12 pages).


## Phase 8B.1 — Hardening, PostgreSQL 17 & Concurrency Verification (2026-12-21)

- **Batch Retry & Missing Phase 8B Requirements:** Implemented `start_batch_retry_sessions` / `POST /api/mistakes/retry/batch/start`, distinct `topics` filter list in `GET /api/mistakes`, frontend pagination (`10`/page with invariant summary metrics), topic filter dropdown, batch retry progress/summary panel, and `Skipped` vs `Incorrect` visual badges.
- **Real Concurrency Bug Fixed:** Added `.populate_existing()` to every `.with_for_update()` query in `mistake_service.py` after real PostgreSQL 17.12 testing caught SQLAlchemy returning cached `status='active'` rows after waiting on a concurrent commit. Added `begin_nested()` savepoints and `RetryAlreadySubmittedError` (`409`).
- **PostgreSQL 17.12 Verified (5/5 in 6.38s):** Tested on disposable isolated cluster `study_pal_test_phase8b1` (`psycopg` v3), covering `0c49e46262ce -> 3c9f1a8d42e7 -> downgrade 2b8e4c7a9103 -> upgrade 3c9f1a8d42e7`, schema/FKs/constraints/indexes, concurrency races, and subject delete cascade. Personal `ai_study_pal_v2` untouched.
- **Tests:** Backend `127 passed, 5 skipped`; PostgreSQL 17 `5/5`; ESLint `0` errors; Vitest `7/7` (`24/24`); build OK; Playwright `mistake-notebook.spec.js` `4/4`, `academic-workflows.spec.js` + `ai-mentor.spec.js` `8/8`, `connected-workflow.spec.js` `desktop-light` `1/1` (`mobile-dark` failed: existing spec does not open mobile drawer). Responsive audit `16/16 OK` (`320`–`1920px` × light/dark).
- **Evidence PDF:** `C:\Users\Ansh Kumar\Downloads\AI_Study_Pal_Phase8B_1_Verified.pdf` (`13` pages, `1,318,356` bytes).


## Phase 8B.2 + Phase 8C — Adaptive Learning Engine (2026-12-21, `feature/adaptive-learning-engine`)

- **Phase 8B.2 (`f4508c7`):** Mobile retry auto-scroll/focus (`scroll-mt-20`, `prefers-reduced-motion`), balanced 5-card mobile stat grid (`col-span-2 sm:col-span-1`), shared `openDashboardSection` helper (`connected-workflow.spec.js` now passes on `mobile-dark`!). Confirmed CPU Scheduling/DRAM mismatch originated strictly from synthetic `capture_phase8b1.mjs`.
- **Adaptive Models & Migration (`4d7e2b9a15c8`):** Added `AdaptiveSession` and `AdaptiveSessionItem` (`down_revision = "3c9f1a8d42e7"`), verified upgrade/downgrade/re-upgrade on SQLite and disposable PostgreSQL 17.12 (`5/5 in 7.65s`).
- **Engine (`adaptive_learning.py`) & API (`/api/adaptive`):** Per-topic learning profiles reusing `classify_mastery_status()`, explainable `[0,1]` priority formula, small-sample dampening, stability-preserving difficulty recommendations, concept transfer deduplication (exact fingerprint + Jaccard ≥ 0.80), strict answer privacy, reload resume, and Mistake Notebook sync.
- **Blueprint UI:** `AdaptivePracticeSection.jsx` (`/dashboard/adaptive`) and Dashboard `Your Personalized Practice` card.
- **Verified:** Backend `132 passed, 5 skipped`; PostgreSQL 17 `5/5`; ESLint `0` errors; Vitest `8/8` (`27/27`); build `1.25s`; overflow `16/16 OK`; Playwright `adaptive-practice.spec.js` `4/4`, `mistake-notebook.spec.js` `4/4`, `connected-workflow.spec.js` `2/2` (`desktop-light` + `mobile-dark`). PDF: `AI_Study_Pal_Phase8C_Adaptive_Learning.pdf` (`12` pages).


## Phase 8C.1 — Automatic PDF-Based Adaptive Generation & Validation (2026-12-21)

- Integrated `quiz_generator.generate_grounded_mcqs()` into `adaptive_learning.compose_adaptive_session_plan(..., allow_generate=True)` so PDF-only students with zero manual bank items generate grounded MCQs offline with real `{document_title, page_number}` provenance and zero Gemini quota consumption.
- Fixed real `DocumentPage.text_content` bug (previously `extracted_text`) and `chunk_document_pages` `"text_content"` key mismatch in `adaptive_learning.py`.
- Upgraded `classify_practice_relation()` to distinguish `concept_transfer` (shared entity anchor + different intent) from `related_topic` (same broad topic, different concept) and `exact_retry`.
- Added HTTP `422` guard for empty evidence (never persists `0/0` completed sessions), shortfall transparency banner, post-submit `question_origin`/`practice_classification`, and pluralization fixes.
- Verified: backend `134 passed, 5 skipped`, PostgreSQL 17.12 `5/5`, ESLint `0` errors, Vitest `8/8` (`27/27`), build `1.36s`, Playwright `adaptive-practice.spec.js` (including PDF-only test) `4/4`. Evidence PDF: `AI_Study_Pal_Phase8C_1_Verified.pdf` (`7` pages).


## Phase 8C.2 + Phase 8D — Syllabus Fix & Intelligent Exam Priority Engine (2026-12-21, `feature/exam-priority-engine`)

- **Phase 8C.2 (`109a561`, `2328151`):** Fixed `nlp_service.flush_summary()` line-boundary flattening so adjacent topics like `RAM - Static and Dynamic` and `Gray Code Conversion` remain separate while preserving numeric/compound terms. Improved offline MCQ distractor locality ranking, renamed `verified question` -> `source-grounded question`, and compacted the mobile Adaptive Practice active question header.
- **Phase 8D (`477f1b2`, `8746e1e`, frontend):** Added `exam_priority_engine.py` (`0.35*pyq + 0.35*learning + 0.20*prep + 0.10*staleness`, bounded `[0,1]`, never framed as probability), safe PYQ deduplication/either-or/unknown-marks handling, read-only time-budget preview (`Study First`, `Practise Next`, `Quick Revision`, `Outside Budget`), Survival Mode (`days_remaining <= 7`), `/api/exam-priority/*` routes, Blueprint `ExamPrioritiesSection.jsx` (`/dashboard/exam-priorities`), and Dashboard `Your Exam Priorities` card.
- **Verified:** Backend `138 passed, 5 skipped`; PostgreSQL 17.12 `5/5 (4.67s)`; ESLint `0` errors; Vitest `9/9` (`30/30`); build `1.93s`; overflow `16/16 OK`; Playwright `exam-priority.spec.js` `4/4 (57.7s)`. Evidence PDF: `AI_Study_Pal_Phase8D_Exam_Intelligence.pdf` (`9` pages).
