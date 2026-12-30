# AI Study Pal — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history. For full architecture, API, database, and formula details, read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md).

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Active Branch:** `main` & `feature/feedback-integration` (synchronized)
- **Latest Completed Phase:** **Phase 8N.6 — Google Feedback Form Integration & UI Polish** (Sidebar `Give Feedback`, Landing footer `Feedback`, Guest Demo Exit `Share Your Experience`; Vitest `23/23` `93/93`, ESLint `0` errors, build `1.57s`)
- **Next Planned Step:** Configure real operator contact info and review draft `/privacy` and `/terms` before public hosting, and optionally install `.\scripts\cleanup-guests.ps1 -Install` for 30-minute background guest cleanup.
- **Alembic Head:** `b5e9a3d2c4f8` (22 migrations, 38 tables; personal `ai_study_pal_v2` migrated to `b5e9a3d2c4f8`)
- **Verified Results:** Backend `pytest -q`: **`279 passed, 11 skipped (76.00s)`**; PG17: **`11 passed (6.83s)`**; ESLint: **`0` errors**; Vitest: **`22/22` (`90/90`, `12.00s`)**; Build: **`924ms`**; Full Playwright E2E (17 specs × 4 projects): **`89 passed, 3 skipped (12.4m)`**.

## Must Preserve
- Personal `ai_study_pal_v2` PostgreSQL database, private PDFs, and `.env` (never read/print/commit secrets).
- All existing routes, models, CSRF/auth checks, offline-first fallbacks, and opt-in Gemini consent/quota rules (`50`/`450`).
- Blueprint dark/light theme system and micro-animations (`DayNightToggle`, `NewtonCradleLoader`, `EyeFollow`, `DynamicIslandNav`, `TaffyUploadButton` live XHR `%`, `BlueprintIntro`, `BlueprintFlashcardStack`).
- Do **not** merge, deploy, force push, or delete branches without explicit user approval.

## Where To Resume
1. Check `git status -s` and `git branch --show-current`.
2. Read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md) and [`CURRENT_STATUS.md`](./CURRENT_STATUS.md).
3. Use [`TESTING_GUIDE.md`](../guides/TESTING_GUIDE.md) for Python virtual-environment and Playwright commands.
4. **Before ending your session:** update [`CURRENT_STATUS.md`](./CURRENT_STATUS.md) and this file (`AI_HANDOFF.md`).

## Detailed Docs
- Consolidated Handoff: [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md)
- Rules: [`AGENTS.md`](../../AGENTS.md)
- Architecture, DB & API: [`PROJECT_CONTEXT.md`](../architecture/PROJECT_CONTEXT.md)
- History & fixed bugs: [`DEVELOPMENT_HISTORY.md`](../history/DEVELOPMENT_HISTORY.md)
- UI & animations: [`DESIGN_SYSTEM.md`](../architecture/DESIGN_SYSTEM.md)
- Testing: [`TESTING_GUIDE.md`](../guides/TESTING_GUIDE.md)
- Future plans: [`ROADMAP.md`](../history/ROADMAP.md)
