# AI Study Pal V2 — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history. For full architecture, API, database, and formula details, read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md).

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Active Branch:** `feature/active-session-management` (synchronized with `main`)
- **Latest Completed Phase:** **Phase 8H.5B — Active Sessions & Device Management**
- **Next Planned Step:** Optional Mock Exam `OR` branching execution.
- **Alembic Head:** `9c5e2b7f31a8` (20 migrations; personal `ai_study_pal_v2` backed up at `Downloads\AI_Study_Pal_Database_Backup_20261226_125519` and upgraded to `9c5e2b7f31a8`, `37` tables). Note: legacy browser cookies without `auth_sid`/`auth_secret` require a one-time fresh sign-in.
- **Verified Results:** Backend pytest **`216 passed, 8 skipped (73.62s)`**, disposable PG17 (`scripts/run-pg17-tests.ps1`) **`8 passed (11.39s)`** + `8b4d1f6a20c9` ↔ `9c5e2b7f31a8` roundtrip, ESLint `0` errors, Vitest `20/20` (`84/84`, `17.57s`), build `1.49s`, Playwright E2E **`76 passed (10.5m)`**.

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
