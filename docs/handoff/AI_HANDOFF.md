# AI Study Pal — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history. For full architecture, API, database, and formula details, read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md).

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Active Branch:** `main` & `feature/guest-demo-experience` (synchronized)
- **Latest Completed Phase:** **Phase 8J.3 — Authorized Database Migration, Final Release Verification, Documentation & GitHub Sync**
- **Next Planned Step:** Configure real operator contact info and review draft `/privacy` and `/terms` before public hosting, and optionally install `.\scripts\cleanup-guests.ps1 -Install` for 30-minute background guest cleanup.
- **Alembic Head:** `a4d8f2c1b9e7` (21 migrations, 37 tables; personal `ai_study_pal_v2` migrated to `a4d8f2c1b9e7`)
- **Verified Results:** Backend `pytest -q`: **`272 passed, 10 skipped (111.88s)`**; PG17: **`10 passed (11.97s)`**; ESLint: **`0` errors**; Vitest: **`22/22` (`90/90`, `16.86s`)**; Build: **`1.55s`**; Full Playwright E2E (17 specs × 4 projects): **`89 passed, 3 skipped (12.6m)`**.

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
