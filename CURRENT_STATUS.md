# AI Study Pal V2 — Current Status

> **Last Updated:** 2026-12-21  
> **Active Branch:** `feature/academic-source-intelligence`  
> **HEAD Commit (before latest commit):** `8321eec`  
> **Pushed Branches on GitHub (`origin`):** `main` (`2ac350d`), `v2-development` (`fe0c167`), `feature/ai-mentor` (`9b21915`), `feature/academic-quality` (`d23004d`), `feature/premium-microinteractions` (`df569a8`)  
> **Local-only Branches (not yet pushed):** `feature/taffy-upload` (`d22db78`), `feature/academic-source-intelligence` (includes portable docs + live Taffy progress %)

## 1. Latest Completed Features

- **Real-Time Percentage Progress on `TaffyUploadButton`:**
  - Smooth clamped numeric percentage interpolation (`Uploading 12%` → `38%` → `67%` → `92%` — never exceeds actual XHR `loaded/total` bytes).
  - SVG-clipped animated liquid progress fill with soft leading meniscus sheen synchronized with the traveling membrane bulge.
  - Shows `"Extracting PDF..."` at `100%` transfer while backend runs PyMuPDF, and `"Uploaded 100%"` with drawn checkmark + particles only after HTTP 2xx confirmation.
  - Throttled screen-reader milestone announcements (`25%`, `50%`, `75%`), full `prefers-reduced-motion` support, and video evidence (`AI_Study_Pal_Taffy_Progress.webm`, `3.84 MB`).
- **Portable AI Context System (`8321eec`):** `AGENTS.md`, `PROJECT_CONTEXT.md`, `DEVELOPMENT_HISTORY.md`, `CURRENT_STATUS.md`, `DESIGN_SYSTEM.md`, `TESTING_GUIDE.md`, `ROADMAP.md`, `AI_HANDOFF.md`, and `.agents/rules/context.md`.
- **Phase 7B.2 — Academic Source Intelligence & Mobile Composer Fixes (`3e38ae6`):**
  - Centralized content-aware `backend/app/services/evidence_selector.py` rejecting unsolved PYQs, exam imperatives, marks, syllabus lists, and metadata regardless of misleading filenames; extracts answer bodies from solved PYQs.
  - Wired `doc.category` + `select_explanatory_evidence` into Viva (`viva.py`, `viva_engine.py`) and Smart Revision (`revision.py`, `sm2.py`).
  - Fixed mobile AI Mentor composer placeholder clipping (`rows={2}`, `min-h-[60px] sm:min-h-[48px]`, clear inline height when empty).
  - Added 16 unseen-subject regression tests (`backend/tests/test_evidence_intelligence.py`) across Digital Electronics, Operating Systems, DBMS, and Computer Networks.
- **Phase 7B.1 — Taffy Upload Button (`feature/taffy-upload`)**:
  - Deformable SVG Bézier membrane `TaffyUploadButton.jsx` integrated into `UploadDocumentModal.jsx` with hover stretch, PDF absorption, traveling liquid bulge (real XHR progress or indeterminate glide), emerald flood + drawn checkmark + 4 particles, and red error/retry state.
- **Phase 7A & 7A.1 — Premium Micro-Interactions (`feature/premium-microinteractions`)**:
  - `DayNightToggle`, `NewtonCradleLoader`, `EyeFollow`, `DynamicIslandNav`, zero white flash on dark reload, unified mastery classification (`MIN_QUESTIONS_FOR_STRONG = 3`), and deterministic E2E login selectors.

## 2. Latest Verified Test Results

- **Backend pytest:** `112 passed, 3 skipped in 26.26s` (3 skipped tests are PostgreSQL integration tests that pass sequentially on isolated Postgres 17).
- **Isolated PostgreSQL 17 integration (last run on `d23004d`, zero schema changes since):** `3 passed in 3.80s`.
- **Frontend ESLint (`npm run lint`):** Passed (`0` errors).
- **Frontend Vitest (`npm test`):** `3/3` files, `9/9` tests passed.
- **Frontend Production Build (`npm run build`):** Passed in `1.67s`.
- **Playwright E2E (`academic-workflows.spec.js` + `ai-mentor.spec.js` across all 4 projects):** `8 passed (2.7m)`.

## 3. Known Issues & Honest Limitations

1. **Offline Viva partial-excerpt negation:** When a student's answer mentions both concepts (e.g., SRAM `"never needs refresh cycles"` + DRAM) while the 2-sentence selected excerpt covers only one (DRAM without negation words), the offline heuristic negation check in `viva_engine.py` can still flag a false contradiction (`3.0/10`). Wider excerpt context or consented Gemini rubric grading avoids this.
2. **Transitional light-mode CSS overrides in `frontend/src/index.css`:** Global `html[data-theme="light"] .bg-slate-900` and `.text-white` helpers still exist for unrefactored legacy modules. New SVG/custom-surface components should use semantic tokens or explicit inline colors.
3. **Playwright `reducedMotion: "reduce"` default:** `frontend/playwright.config.js` runs permanent E2E specs with reduced motion enabled. Full-motion recordings use dedicated ad-hoc specs with `reducedMotion: "no-preference"`.
4. **Flask dev server reload:** If the background Flask daemon is running without auto-reloader for newly added modules, restart it to pick up `evidence_selector.py` changes live.

## 4. Exact Next Development Step

1. Visually review and (when explicitly approved by the user) safely push `feature/taffy-upload` and `feature/academic-source-intelligence` to GitHub after a secret scan.
2. Improve offline Viva excerpt selection in `viva_engine.py` to prefer balanced multi-sentence excerpts when a topic compares two concepts (e.g., SRAM vs DRAM), and scope negation checking per clause/sentence rather than whole paragraph.
3. Gradually retire the transitional `.bg-slate-900` / `.text-white` light-mode rules in `frontend/src/index.css` by converting remaining legacy utility classes to semantic tokens.
