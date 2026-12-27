# AI Study Pal V2 — AI Assistant Handoff Card

Use this card to orient any new AI coding assistant in under 60 seconds without prior chat history. For full architecture, API, database, and formula details, read [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md).

## Where You Are
- **Repository:** `AI-Study-Pal-V2-glass-v4` (`https://github.com/anshkr2006/AI-STUDY-PAL.git`)
- **Active Branch:** `feature/academic-content-grounding` (checkpointed from `main` @ `58413a8`)
- **Latest Completed Phase:** **Phase 8I.4A — Answer Evaluation Accuracy Corrections** (Phase 8I.2–8I.4A mid-development checkpoint)
- **Next Planned Step:** **Phase 8I.5 — Adaptive Learning and Genuine Mastery** (`distinct_question_ids` guard, trajectory-aware difficulty) & PYQ/Syllabus precision (before public hosting, configure real operator contact info and review draft `/privacy` and `/terms`).
- **Alembic Head:** `9c5e2b7f31a8` (20 migrations, 37 tables; personal `ai_study_pal_v2` at `9c5e2b7f31a8`, untouched in Phase 8I.1–8I.4A)
- **Verified Results:** Full backend `pytest -q`: **`244 passed, 9 skipped (87.31s)`**; Phase 8I.4A 102-case benchmark: **`96.1%` (`98/102`, `0` FP, `0` FN)** ONNX / **`95.1%` (`97/102`, `0` FP, `0` FN)** TF-IDF; 32-case holdout: **`93.8%` (`30/32`)** ONNX / **`87.5%` (`28/32`)** TF-IDF; exact-reference feedback check: **`24/24`**.
- **Remaining Limitations:** Brief partial definitions (`[20]`, `[36]`, `[76]`), TF-IDF lexical-gap paraphrases (`[84]`, `[86]`, `[97]`, `[H09]`, `[H21]`), and holdout `[H02]`/`[H06]` acronym/swap edge cases remain out-of-band.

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
