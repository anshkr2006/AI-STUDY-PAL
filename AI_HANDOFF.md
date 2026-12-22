# AI Study Pal V2 — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history. For full architecture, API, database, and formula details, read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md).

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Active Branch:** `feature/mock-exam-simulator` (branched from `feature/exam-priority-engine` @ `121f709`)
- **Latest Completed Phase:** **Phase 8E.3 — Final Evidence Correction, Documentation Audit & Safe GitHub Backup**
- **Next Planned Phase:** **Phase 8F — Personalized Exam Readiness and Learning Insights**
- **Alembic Head:** `5e8f3c1b29d4` (16 migrations; personal `ai_study_pal_v2` DB has **not** been migrated to `3c9f1a8d42e7`, `4d7e2b9a15c8`, or `5e8f3c1b29d4`)
- **Verified Results:** Backend `151 passed, 6 skipped (22.54s)`, 9-subject evaluator benchmark `2/2` (`54` core + `4` targeted = `58` evaluated cases, 0 ordering violations, 0 contradiction false pos/neg), PostgreSQL 17.12 **`6 passed (5.85s)`** (incl. concurrent mock-exam submit), ESLint `0` errors, Vitest `11/11` (`35/35`, `4.90s`), build OK (`835ms`), Playwright E2E `mock-exams.spec.js` **`4 passed (51.7s)`** (full 32-test 7-spec suite passed in `6.7m` in Phase 8E.2).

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
