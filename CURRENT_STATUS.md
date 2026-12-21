# AI Study Pal V2 — Current Status

> **Last Updated:** 2026-12-21  
> **Active Branch:** `feature/blueprint-experience`  
> **Latest Feature Commits:** `2854ba1` (Blueprint tokens + GSAP), `6234655` (`BlueprintIntro`), `0559431` (Hero + 3D flashcards + ScrollTrigger story), `a33a698` (public route transitions), `3e89306` (portal fix + mobile footer + Vitest tests)  
> **Pushed Branches on GitHub (`origin`):** `main` (`2ac350d`), `v2-development` (`fe0c167`), `feature/ai-mentor` (`9b21915`), `feature/academic-quality` (`d23004d`), `feature/premium-microinteractions` (`df569a8`)  
> **Local-only Branches (not yet pushed):** `feature/taffy-upload` (`d22db78`), `feature/academic-source-intelligence` (`21fb8ef`), `feature/blueprint-experience`

## 1. Latest Completed Features

- **Phase 7C.1–7C.4B — Blueprint Design System & Cinematic Landing Experience (`feature/blueprint-experience`):**
  - Scoped Blueprint design tokens in `frontend/src/styles/blueprint.css` (`.bp-shell` light `#F7F9FF` / electric blue `#073DF3` / orange `#FF6838` and dark `#080D1C` / `#5278FF` / `#FF895E`) leaving internal dashboard/auth pages visually unchanged.
  - Installed `gsap` and `@gsap/react`.
  - `BlueprintIntro.jsx`: Full-screen royal-blue `0–100%` wireframe-to-paper opening sequence with SVG self-drawing flashcards, atom diagram, dimension callouts, registration crosshairs, `Skip Intro` button, `sessionStorage` once-per-session gating, authenticated skip, `prefers-reduced-motion` support, and `createPortal(..., document.body)` viewport lock.
  - `BlueprintFlashcardStack.jsx`: Dimensional 3-card hero stack (realistic blue binder clip, textured white Physics paper card with accurate atom diagram and `E = mc²`, `F = ma`, `p = mv`, `λ = h/p`, ruled card with orange tab, royal blue bottom card) with `requestAnimationFrame` cursor parallax and ScrollTrigger layer separation.
  - Rebuilt `LandingPage.jsx` with the Blueprint split hero (`Study with / a plan.`), preserved `EyeFollow`, `DynamicIslandNav`, and `DayNightToggle`, plus 6 GSAP `ScrollTrigger` storytelling sections (Organize, Analyze, Interactive Quiz Demo, AI Mentor sample, Plan, FAQ, Final CTA) using native scrolling and smooth reverse scroll.
  - `BlueprintRouteTransition.jsx`: Lightweight `340ms` CSS enter reveal (`animation-fill-mode: backwards`) wrapping `/`, `/login`, and `/signup`.
  - Evidence saved outside Git in Downloads: `AI_Study_Pal_Blueprint_Desktop.webm` (`~7.36 MB`), `AI_Study_Pal_Blueprint_Mobile.webm` (`~0.79 MB`), `AI_Study_Pal_Blueprint_Preview.pdf` (`12` pages, `~1.69 MB`).
- **Previously Completed (Preserved Intact):**
  - Phase 7B.2 (`feature/academic-source-intelligence`): `evidence_selector.py`, balanced 4-sentence Viva excerpts, sentence-scoped negation, Smart Revision filtering, unclipped mobile AI Mentor composer.
  - Phase 7B.1 (`feature/taffy-upload` + live `%`): `TaffyUploadButton` with real-time XHR percentage & SVG-clipped liquid fill.
  - Phase 7A / 7A.1 (`feature/premium-microinteractions`): `DayNightToggle`, `NewtonCradleLoader`, `EyeFollow`, `DynamicIslandNav`, pre-paint dark flash fix, unified `MIN_QUESTIONS_FOR_STRONG = 3`.

## 2. Latest Verified Test Results

- **Backend pytest (no backend changes since `8d6d669`):** `113 passed, 3 skipped in 27.75s`.
- **Isolated PostgreSQL 17 integration:** Last passed `3/3` in `3.80s` on `d23004d` (zero schema changes since).
- **Frontend ESLint (`npm run lint`):** Passed (`0` errors).
- **Frontend Vitest (`npm test`):** `4/4` files, `12/12` tests passed (includes new `src/test/blueprint.test.jsx`).
- **Frontend Production Build (`npm run build`):** Passed in `1.34s`.
- **Playwright E2E (`academic-workflows.spec.js` + `ai-mentor.spec.js` across all 4 projects):** `8 passed (2.8m)`.
- **Blueprint Responsive Overflow Matrix (`320`, `360`, `390`, `430`, `768`, `1024`, `1366`, `1920` × light/dark):** `16/16 OK`.

## 3. Known Issues & Honest Limitations

1. **Internal pages still use existing glassmorphism UI (intentional for Phase 7C):** Login, Signup, and Dashboard pages are reserved for the next Blueprint redesign phase.
2. **Offline Viva heuristic scoring ceiling:** Valid paraphrases receive fair partial credit without false contradictions (`5.4/10 Developing` vs `3.0/10 Needs Review`), though secondary note words are still listed as missing concepts compared to consented Gemini rubric grading.
3. **Transitional light-mode CSS overrides in `frontend/src/index.css`:** Still present for unrefactored legacy modules; Blueprint components use explicit `.bp-*` tokens or inline colors.
4. **Playwright `reducedMotion: "reduce"` default:** Permanent E2E specs run with reduced motion; full-motion videos are captured via temporary `no-preference` scripts.

## 4. Exact Next Development Step

1. Visually review the Blueprint desktop/mobile recordings and PDF; when ready, proceed to the next phase (applying Blueprint polish to Login, Signup, and internal Dashboard surfaces) or approve a safe secret-scanned GitHub push of `feature/taffy-upload`, `feature/academic-source-intelligence`, and `feature/blueprint-experience`.
2. Gradually retire the transitional `.bg-slate-900` / `.text-white` light-mode rules in `frontend/src/index.css`.
