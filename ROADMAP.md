# AI Study Pal V2 — Roadmap

## Completed Phases

- **V2 Core & Auth:** Flask factory, PostgreSQL, CSRF/session auth, subjects, private PDF upload & PyMuPDF extraction.
- **Phase 3 / 3.1:** Syllabus gap analysis, PYQ clustering, NetworkX prerequisite weakness graph, Study Planner, AI Viva, SM-2 Smart Revision, reliability benchmarks.
- **Phase 4 / Semantic & Glass UI:** Optional local ONNX MiniLM embeddings, dark/light glassmorphism design system, responsive dashboard.
- **Phase 5 / 5.2:** Streaming RAG AI Mentor (`gemini-3.5-flash-lite`), multi-turn history, stop/retry/continue, Markdown/KaTeX, quotas (`50`/`450`).
- **Phase 6 / 6.1:** Centralized topic matching, shared `ai_quota.py`, Gemini opt-in controls across Quiz/Viva/Revision, PYQ disambiguation, Planner exam-day exclusion, Syllabus accordions, theme contrast fixes, Mentor source labels.
- **Phase 7A / 7A.1:** `DayNightToggle`, `NewtonCradleLoader`, `EyeFollow`, `DynamicIslandNav`, pre-mount dark flash fix, unified mastery classification (`MIN_QUESTIONS_FOR_STRONG = 3`), E2E login selector fix.
- **Phase 7B.1:** Deformable SVG `TaffyUploadButton` integrated into `UploadDocumentModal`.
- **Phase 7B.2:** Content-aware `evidence_selector.py` across Viva & Smart Revision, mobile AI Mentor composer placeholder fix, 16 unseen-subject regression tests.

## Planned / Future Improvements

### Planned Next Phase
- **Phase 8B — Intelligent Mistake Notebook:** Track recurring mistakes from quizzes and Viva sessions, cluster error patterns by concept, surface targeted remedial flashcards, and link straight to source lecture notes.

### Near-Term Polish
1. **Clause-scoped Viva negation & balanced multi-concept excerpts:** Improve offline `viva_engine.py` so comparative topics (e.g., SRAM vs DRAM) retrieve balanced excerpts covering both concepts and avoid false contradiction penalties.
2. **Retire transitional light-theme CSS overrides:** Replace remaining legacy `.bg-slate-900` / `.text-white` utility usages with semantic theme tokens so transitional rules in `frontend/src/index.css` can be removed cleanly.
3. **Permanent Taffy Vitest/Playwright unit coverage:** Add lightweight unit tests for `buildTaffyPath` / reduced-motion states and `evidence_selector.py` edge cases as new document types arise.

### Medium-Term Enhancements
4. **GitHub branch consolidation (user-approved):** Review, merge verified feature branches into `v2-development` (or `main`), and archive obsolete local checkpoints only with explicit user confirmation.
5. **Drag-and-drop visual highlight zone:** Pair `TaffyUploadButton` with an enhanced visual drop-zone cue in `UploadDocumentModal`.
6. **Expanded solved-PYQ parsing:** Handle multi-column and numbered `Ans (i)` / `(a)` sub-answer structures inside uploaded solved papers.
7. **Deployment readiness (optional):** Production WSGI config, environment validation checklist, HTTPS cookie flags, and automated CI running pytest + ESLint + Vitest + build + Playwright.
