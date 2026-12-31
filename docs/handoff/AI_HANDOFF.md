# AI Study Pal — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history. For full architecture, API, database, and formula details, read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md).

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Active Branch:** `main` & `feature/hosting-optimization` (synchronized)
- **Latest Completed Phase:** **Phase 8O.5 — Final ONNX Optimization Review, Clean-Clone INT8 Docker & 512 MiB Verification** (Lazy imports, `ORT_ENABLE_BASIC`, `batch=8`, `cache=256`, pinned INT8 `model_quint8_avx2.onnx` with SHA-256 verification in `backend/Dockerfile`, Gunicorn `--workers 1 --threads 4`, verified on Ubuntu Linux Docker `--memory=512m`)
- **Next Planned Step:** Configure real operator contact info and review draft `/privacy` and `/terms` before public hosting, and optionally install `.\scripts\cleanup-guests.ps1 -Install` for 30-minute background guest cleanup.
- **Alembic Head:** `b5e9a3d2c4f8` (22 migrations, 38 tables; personal `ai_study_pal_v2` migrated to `b5e9a3d2c4f8`)
- **Verified Results:** Phase 8I Academic Suite: **`58 passed` (FP32 `5.58s` & INT8 `5.60s`)**; Backend `pytest -q`: **`279 passed, 11 skipped (521.15s)`**; PG17: **`11 passed (33.09s)`**; ESLint: **`0` errors**; Vitest (`--maxWorkers=2`): **`23/23` (`93/93`, `176.04s`)**; Build: **`11.90s`**; Full Playwright E2E (17 specs × 4 projects): **`89 passed, 3 skipped (19.8m)`**.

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
