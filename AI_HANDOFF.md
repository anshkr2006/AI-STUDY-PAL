# AI Study Pal V2 — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history. For full architecture, API, database, and formula details, read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md).

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Active Branch:** `feature/exam-readiness-insights` (Phase 8F.5 finalization & Phase 8G.1 read-only DB audit complete)
- **Latest Completed Phase:** **Phase 8F.5 Finalization + Phase 8G.1 Read-Only Database Readiness Audit** (lazy-loaded `@zxcvbn-ts` with `onFocus` preload on `/signup`, 5-tier verification, adaptive Scenarios A–F, and read-only DB migration plan)
- **Next Planned Phase:** **Phase 8G.2 / 8G.3 — Verified Backup & Sequential Migration Application** (only after explicit user approval)
- **Alembic Head:** `5e8f3c1b29d4` (16 migrations; personal DB remains at `2b8e4c7a9103` with 3 additive pending migrations `3c9f1a8d42e7`, `4d7e2b9a15c8`, `5e8f3c1b29d4` — not yet applied)
- **Verified Results:** Backend pytest **`174 passed, 6 skipped (74.60s)`** (`23/23` readiness), ESLint `0` errors, Vitest `14/14` (`53/53`, `7.19s`), build `905ms`, complete Playwright E2E **`44 passed (8.1m)`** across all 4 projects (`PG17` not re-run, last passed `6/6` in 8E.3).

## Must Preserve
- Personal `ai_study_pal_v2` PostgreSQL database, private PDFs, and `.env` (never read/print/commit secrets).
- All existing routes, models, CSRF/auth checks, offline-first fallbacks, and opt-in Gemini consent/quota rules (`50`/`450`).
- Blueprint dark/light theme system and micro-animations (`DayNightToggle`, `NewtonCradleLoader`, `EyeFollow`, `DynamicIslandNav`, `TaffyUploadButton` live XHR `%`, `BlueprintIntro`, `BlueprintFlashcardStack`).
- Do **not** merge, deploy, force push, or delete branches without explicit user approval.

## Where To Resume
1. Check `git status -s` and `git branch --show-current`.
2. Read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md) and [`CURRENT_STATUS.md`](./CURRENT_STATUS.md).
3. Use [`TESTING_GUIDE.md`](./TESTING_GUIDE.md) for exact Windows venv (`..\AI-Study-Pal-V2\backend\venv\Scripts\python.exe`) and Playwright commands.
4. **Before ending your session:** update [`CURRENT_STATUS.md`](./CURRENT_STATUS.md) and this file (`AI_HANDOFF.md`).

## Detailed Docs
- Consolidated Handoff: [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md)
- Rules: [`AGENTS.md`](./AGENTS.md)
- Architecture, DB & API: [`PROJECT_CONTEXT.md`](./PROJECT_CONTEXT.md)
- History & fixed bugs: [`DEVELOPMENT_HISTORY.md`](./DEVELOPMENT_HISTORY.md)
- UI & animations: [`DESIGN_SYSTEM.md`](./DESIGN_SYSTEM.md)
- Testing: [`TESTING_GUIDE.md`](./TESTING_GUIDE.md)
- Future plans: [`ROADMAP.md`](./ROADMAP.md)
