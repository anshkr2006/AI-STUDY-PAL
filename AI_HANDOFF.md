# AI Study Pal V2 — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history. For full architecture, API, database, and formula details, read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md).

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Active Branch:** `feature/secure-email-authentication` (Phase 8H.1 & 8H.2 Email OTP Verification & Secure Password Recovery — awaiting developer review, uncommitted)
- **Latest Completed Phase:** **Phase 8H.1 & 8H.2 — Secure Password Recovery & Email Verification**
- **Next Planned Step:** Developer review of `feature/secure-email-authentication`, followed by authorized commit and personal DB migration (`6f9a2d4c81e3`).
- **Alembic Head:** `6f9a2d4c81e3` (17 migrations)
- **Verified Results:** Backend pytest **`192 passed, 6 skipped (47.51s)`** (`38/38` security/auth), PG17 integration **`6 passed (8.57s)`** + `6f9a2d4c81e3` rehearsal, ESLint `0` errors, Vitest `17/17` (`69/69`, `20.77s`), build `1.48s`, complete Playwright E2E **`68 passed (12.5m)`** across all 4 projects.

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
