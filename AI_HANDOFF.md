# AI Study Pal V2 — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history.

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Current local branch:** `feature/intelligent-mistake-notebook` (local only, branched from `feature/phase8a-academic-engine` @ `2edcaa0`)
- **Latest completed work:** **Phase 8B.1 — Mistake Notebook Hardening & PostgreSQL 17 Verification** (batch retry `POST /api/mistakes/retry/batch/start`, topic filter, pagination, skipped badge, `.populate_existing()` + `FOR UPDATE` concurrency fix, **5/5 PostgreSQL 17.12 integration tests**, 6 new Vitest tests, 13-page `AI_Study_Pal_Phase8B_1_Verified.pdf`). Personal `ai_study_pal_v2` DB has **NOT** been migrated yet.
- **Latest verified results:** Backend `127 passed, 5 skipped`, PostgreSQL 17 **`5/5 passed (6.38s)`**, ESLint `0` errors, Vitest `7/7` (`24/24`), build OK, Playwright `mistake-notebook.spec.js` (4/4), `academic-workflows.spec.js` + `ai-mentor.spec.js` (8/8), `connected-workflow.spec.js` (`desktop-light` 1/1), overflow audit `16/16 OK`.
- **Baseline pushed branches on GitHub:**
  - `main` (`2ac350d`)
  - `v2-development` (`fe0c167`)
  - `feature/ai-mentor` (`9b21915`)
  - `feature/academic-quality` (`d23004d`)
  - `feature/premium-microinteractions` (`df569a8`)
  - `feature/taffy-upload` (`d22db78`), `feature/academic-source-intelligence` (`21fb8ef`), `feature/blueprint-experience` (`4db8ed8`), `feature/blueprint-workspace` (`8cff2c0`), `feature/blueprint-polish` (`fb7f8a3`), `feature/phase8a-academic-engine` (`2edcaa0`)
- **Unpushed local feature branch:** `feature/intelligent-mistake-notebook` (current)

## What Is Already Completed (Do Not Rebuild)
- Full-stack Flask + SQLAlchemy + PostgreSQL + React 19 + Vite 8 + Tailwind v4 + Framer Motion + GSAP app.
- 14 Alembic migrations (head: `3c9f1a8d42e7`), strict `user_id` ownership, session + CSRF protection.
- Complete Blueprint UI across Landing, Login, Signup, Dashboard Shell, Dashboard Overview, and all internal academic modules (Subjects, Materials, Syllabus Analyzer, PYQ Analyzer, Quizzes & Weakness, AI Viva, Smart Revision, Study Planner, AI Mentor, Settings).
- Streaming RAG AI Mentor (English/Hindi/Hinglish, `gemini-3.5-flash-lite`, opt-in consent, `50`/`450` daily quota, offline fallback, unclipped mobile composer).
- Content-aware `evidence_selector.py` prioritizing explanatory lecture notes and solved PYQs.
- Micro-animations preserved: `DayNightToggle`, `NewtonCradleLoader`, `EyeFollow`, `DynamicIslandNav`, `TaffyUploadButton` (live XHR `%`), `BlueprintIntro`, `BlueprintFlashcardStack`.
- Verified baseline: backend `113 passed, 3 skipped`, ESLint `0` errors, Vitest `5/5` (`14/14`), build OK, Playwright `8/8` (`2.4m`), overflow matrix `16/16 OK`.

## Must Preserve
- Personal `ai_study_pal_v2` PostgreSQL database, private PDFs, and `.env` (never read/print/commit secrets).
- All existing routes, models, CSRF/auth checks, offline-first fallbacks, and opt-in Gemini consent/quota rules.
- All micro-animations listed above and the Blueprint dark/light theme system.
- Do **not** push, merge, deploy, or delete branches without explicit user approval.

## Where To Resume
1. Check `git status -s` and `git branch --show-current`.
2. Read [`CURRENT_STATUS.md`](./CURRENT_STATUS.md) and [`PHASE_7D_PROGRESS.md`](./PHASE_7D_PROGRESS.md).
3. Use [`TESTING_GUIDE.md`](./TESTING_GUIDE.md) for exact Windows venv (`..\AI-Study-Pal-V2\backend\venv\Scripts\python.exe`) and Playwright commands.
4. **Before ending your session:** update [`CURRENT_STATUS.md`](./CURRENT_STATUS.md) and this file (`AI_HANDOFF.md`).

## Detailed Docs
- Rules: [`AGENTS.md`](./AGENTS.md)
- Architecture, DB & API: [`PROJECT_CONTEXT.md`](./PROJECT_CONTEXT.md)
- History & fixed bugs: [`DEVELOPMENT_HISTORY.md`](./DEVELOPMENT_HISTORY.md)
- UI & animations: [`DESIGN_SYSTEM.md`](./DESIGN_SYSTEM.md)
- Testing: [`TESTING_GUIDE.md`](./TESTING_GUIDE.md)
- Future plans: [`ROADMAP.md`](./ROADMAP.md)
