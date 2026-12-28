# AI Study Pal V2 — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history. For full architecture, API, database, and formula details, read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md).

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Active Branch:** `main` synchronized with `feature/academic-content-grounding`
- **Latest Completed Phase:** **Phase 8I.10 — Final OR Verification & GitHub Backup**
- **Next Planned Step:** **Phase 8J — Guest Demo implementation** (before public hosting, configure real operator contact info and review draft `/privacy` and `/terms`).
- **Alembic Head:** `9c5e2b7f31a8` (20 migrations, 37 tables; personal `ai_study_pal_v2` at `9c5e2b7f31a8`, untouched in Phase 8I.1–8I.10)
- **Verified Results:** Phase 8I.10 targeted: backend `pytest` (`test_phase8i9_final_verification.py` + `test_mock_exams.py`): **`7 passed (4.18s)`**; ESLint: **`0` errors**; Vitest: **`21/21` (`88/88`, `11.52s`)**; Build: **`990ms`**; Playwright `mock-exams.spec.js` (`desktop-dark` + `mobile-light`): **`4/4` (`48.8s`)**. Phase 8I.9 full suite: backend `263 passed, 9 skipped`, PG17 `9 passed`, Playwright `80/80`.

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
