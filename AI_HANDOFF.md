# AI Study Pal V2 — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history. For full architecture, API, database, and formula details, read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md).

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Active Branch:** `feature/account-privacy-management` (uncommitted Phase 8H.6 work, branched from `main` @ `6cb252d`)
- **Latest Completed Phase:** **Phase 8H.6A — Account Deletion, Data Export & Privacy Controls**
- **Next Planned Step:** Academic intelligence, question quality, learning accuracy, and AI evaluation (before public hosting, configure real operator contact info and review draft `/privacy` and `/terms`).
- **Alembic Head:** `9c5e2b7f31a8` (20 migrations, 37 tables; personal `ai_study_pal_v2` at `9c5e2b7f31a8`, untouched in Phase 8H.6/8H.6A)
- **Verified Results:** Backend pytest **`222 passed, 9 skipped (47.97s)`**, disposable PG17 (`scripts/run-pg17-tests.ps1`) **`9 passed (11.65s)`**, ESLint `0` errors, Vitest `21/21` (`87/87`, `14.20s`), build `1.85s`, Playwright **`76 initial passes + 4 successful reruns after selector correction`** (`80/80` passing across all 4 projects).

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
