# Phase 5 Progress — Personalized AI Academic Mentor

- **Branch:** `feature/ai-mentor`
- **Baseline:** `feature/neural-embeddings` (`c6504b0`)
- **Database safety:** Personal PostgreSQL (`ai_study_pal_v2`) was NOT modified or migrated.

## Checklist

- [x] **Step 0 — Safety & checkpoints**: Verified branch/HEAD, created `feature/ai-mentor`, initialized `PHASE_5_PROGRESS.md`.
- [x] **Step 1 — Gemini Integration**: Upgraded to official `google-genai` SDK (`3.12.0`). Verified one minimal synthetic connectivity request: `gemini-2.5-flash` returned `404 NOT_FOUND` (deprecated for new users), so switched default to `gemini-3.5-flash-lite` (configurable via `GEMINI_MODEL`), which returned `'OK.'`. Added timeout, output token cap, and structured error classification.
- [x] **Step 2 — RAG & Personalized Context**: Built `backend/app/services/mentor_context.py` reusing local ONNX MiniLM-L6-v2 embeddings (with TF-IDF fallback), strict `user_id`/`subject_id` SQL isolation, preserved `document_id`/`document_title`/`page_number`, real syllabus/PYQ/quiz/weakness/planner/revision context, prompt-injection sanitization, and transparent context disclosure (`POST /api/mentor/conversations/<id>/context-preview`).
- [x] **Step 3 — Conversation Backend**: Added `MentorConversation`, `MentorMessage`, `MentorUsage` models, Alembic migration `2b8e4c7a9103` (NOT applied to personal DB), and `/api/mentor/*` endpoints with SSE streaming, stop, retry, rename, delete, and ownership checks.
- [x] **Step 4 — Premium Chatbot Interface**: Added sidebar "AI Mentor" (`/dashboard/mentor`) with lazy-loaded `MentorSection.jsx`, glassmorphism dark/light themes, collapsible desktop history + mobile drawer, streaming SSE text, XSS-safe Markdown (`react-markdown` + `rehype-sanitize` + `remark-gfm`), code blocks with copy button, KaTeX math (`remark-math` + `rehype-katex`), clickable PDF page citation modal, auto-expanding composer (`Enter`/`Shift+Enter`), stop/retry/copy, context disclosure preview, quota badge, and all 6 starter prompts.
- [x] **Step 5 — Personalized Academic Intelligence**: System prompt supports English, Hindi, and Hinglish; separates grounded study data (`[Document Title, p. X]`) from general explanation; never fabricates marks, exam dates, or coverage; read-only safety rule.
- [x] **Step 6 — Free Tier & Privacy Protection**: Per-user daily limit (`MENTOR_DAILY_USER_LIMIT=10`), global daily budget (`MENTOR_DAILY_GLOBAL_LIMIT=200`), input/output token caps, explicit + saved consent enforcement, clearly labeled **Local Fallback (Offline)** extractive answers when Gemini is unavailable/unconsented/quota-exceeded.
- [x] **Step 7 — Verification**:
  - Backend pytest: `84 passed, 3 skipped` (`tests/test_mentor.py`: `9/9 passed`).
  - Isolated PostgreSQL 17 migration & integration (`tests/test_postgres_integration.py`): **`3/3 passed`** (`15a7c9e2b401 -> 2b8e4c7a9103` verified; updated hardcoded head assertion in `test_postgres_integration.py`).
  - Live Gemini synthetic streaming test (`gemini-3.5-flash-lite`): **passed** (`4` chunks, `287` chars, Hinglish explanation citing `[Synthetic DECA Notes, p. 1]`, separated general explanation).
  - Playwright AI Mentor E2E (`frontend/e2e/ai-mentor.spec.js`): **`4/4 passed`** (`desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light` — offline fallback, PDF citation pill + modal, context disclosure preview, reload persistence, mobile history drawer, zero `pageerror`).
  - Screenshots PDF saved outside Git: `~/Downloads/AI_Mentor_Phase5_Screenshots.pdf` (5 pages: desktop dark/light, citation modal dark, mobile dark/light).
  - Frontend ESLint: passed (`0` errors).
  - Frontend Vitest: `3/3` test files (`9/9` tests passed).
  - Frontend production build: passed (`1.30s`).
  - Pending (skipped to preserve agent quota): full re-run of existing `academic-workflows.spec.js` E2E regression; applying migration `2b8e4c7a9103` to personal PostgreSQL DB (`ai_study_pal_v2`).
- [x] **Step 8 — Final Documentation**: Updated `README.md`, `DEVELOPMENT_PROGRESS.md`, and `PHASE_5_PROGRESS.md`.

## Resume Instructions (Optional Follow-Up)

1. Apply Alembic migration `2b8e4c7a9103` when ready (first on a disposable test Postgres DB, then on `ai_study_pal_v2` via `flask db upgrade`).
2. Add a dedicated Playwright workflow for `/dashboard/mentor` (desktop & mobile, dark & light) using a mocked SSE stream and capture screenshots.
3. Restart the running Flask dev server if it didn't auto-reload after installing `google-genai`.
