# AI Study Pal V2 — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history.

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Current local branch:** `feature/blueprint-experience`
- **Latest completed work:** Phase 7C.1–7C.4B Blueprint Design System & Cinematic Landing Experience (`BlueprintIntro` 0–100% loader, `BlueprintFlashcardStack` 3D hero, GSAP `ScrollTrigger` story sections, `BlueprintRouteTransition`), plus Phase 7B.2 (`21fb8ef`), portable context system (`8321eec`), and real-time `%` `TaffyUploadButton` (`2705d11`).
- **Baseline pushed branches on GitHub:**
  - `main` (`2ac350d`)
  - `v2-development` (`fe0c167`)
  - `feature/ai-mentor` (`9b21915`)
  - `feature/academic-quality` (`d23004d`)
  - `feature/premium-microinteractions` (`df569a8`)
- **Unpushed local feature branches:** `feature/taffy-upload` (`d22db78`), `feature/academic-source-intelligence` (`21fb8ef`), `feature/blueprint-experience`

## What Is Already Completed (Do Not Rebuild)
- Full-stack Flask + SQLAlchemy + PostgreSQL + React 19 + Vite 8 + Tailwind v4 + Framer Motion app.
- 13 Alembic migrations (head: `2b8e4c7a9103`), strict `user_id` ownership, session + CSRF protection.
- Subjects, Materials (PyMuPDF page extraction + private storage + `TaffyUploadButton`), Syllabus Gap Analyzer, PYQ Analyzer, Quizzes, Weakness Detection (unified `MIN_QUESTIONS_FOR_STRONG = 3`), Study Planner, AI Viva, Smart Revision (SM-2), Analytics Dashboard, Settings.
- Streaming RAG AI Mentor (English/Hindi/Hinglish, `gemini-3.5-flash-lite`, opt-in consent, `50`/`450` daily quota, offline fallback, unclipped mobile composer).
- Content-aware `evidence_selector.py` prioritizing explanatory lecture notes and solved PYQs over unsolved questions/syllabus lists/metadata.
- Micro-animations: `DayNightToggle`, `NewtonCradleLoader`, `EyeFollow` (landing navbar only), `DynamicIslandNav`, `TaffyUploadButton`.
- Verified baseline: backend `113 passed, 3 skipped`, ESLint `0` errors, Vitest `12/12`, build `1.34s`, Playwright `8/8` across desktop/mobile × dark/light.

## Must Preserve
- Personal `ai_study_pal_v2` PostgreSQL database, private PDFs, and `.env` (never read/print/commit secrets).
- All existing routes, models, CSRF/auth checks, offline-first fallbacks, and opt-in Gemini consent/quota rules.
- All 5 micro-animations listed above and the glassmorphism dark/light theme system.
- Do **not** push, merge, deploy, or delete branches without explicit user approval.

## Where To Resume
1. Check `git status -s` and `git branch --show-current`.
2. Read [`CURRENT_STATUS.md`](./CURRENT_STATUS.md) for the exact next step and known limitations (top items: user-approved push of `feature/taffy-upload` & `feature/academic-source-intelligence`; clause-scoped offline Viva negation + balanced multi-concept excerpts; retiring transitional light-mode CSS overrides).
3. Use [`TESTING_GUIDE.md`](./TESTING_GUIDE.md) for exact Windows venv (`..\AI-Study-Pal-V2\backend\venv\Scripts\python.exe`) and Playwright commands.
4. **Before ending your session:** update [`CURRENT_STATUS.md`](./CURRENT_STATUS.md) and this file (`AI_HANDOFF.md`).

## Detailed Docs
- Rules: [`AGENTS.md`](./AGENTS.md)
- Architecture, DB & API: [`PROJECT_CONTEXT.md`](./PROJECT_CONTEXT.md)
- History & fixed bugs: [`DEVELOPMENT_HISTORY.md`](./DEVELOPMENT_HISTORY.md)
- UI & animations: [`DESIGN_SYSTEM.md`](./DESIGN_SYSTEM.md)
- Testing: [`TESTING_GUIDE.md`](./TESTING_GUIDE.md)
- Future plans: [`ROADMAP.md`](./ROADMAP.md)
