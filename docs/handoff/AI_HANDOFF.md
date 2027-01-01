# AI Study Pal — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history. For full architecture, API, database, and formula details, read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md).

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Active Branch:** `main` & `fix/guest-mode-ui-and-analyzer-consistency` (synchronized)
- **Latest Completed Phase:** **Phase 8O.22 — Guest Mode UI Refinement, Analyzer Subject Consistency & Final Cleanup** (Compact mint-dot `Guest Mode` banner + merged workspace switcher, Syllabus/PYQ saved-report subject synchronization, refreshed guest documentation screenshots, and repository cleanup)
- **Next Planned Step:** Continue feature or maintenance work from synchronized `main`.
- **Alembic Head:** `c7e2b9a4d1f0` (23 migrations, 38 tables)
- **Verified Results:** Backend `pytest -q`: **`294 passed, 11 skipped (92.40s)`**; ESLint: **`0` errors**; Vitest (`--maxWorkers=2`): **`25/25` (`97/97`, `26.28s`)**; Build: **`905ms`**; Playwright (`guest-demo.spec.js` + `academic-workflows.spec.js` × 4 projects): **`18 passed, 6 skipped (2.6m)`**.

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
