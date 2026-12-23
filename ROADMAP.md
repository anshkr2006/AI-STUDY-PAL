# AI Study Pal V2 — Roadmap

## Completed Phases

- **V2 Core & Auth:** Flask factory, PostgreSQL, CSRF/session auth, subjects, private PDF upload & PyMuPDF extraction.
- **Phase 3 / 3.1:** Syllabus gap analysis, PYQ clustering, NetworkX prerequisite weakness graph, Study Planner, AI Viva, SM-2 Smart Revision, reliability benchmarks.
- **Phase 4 / Semantic & Glass UI:** Optional local ONNX MiniLM embeddings, dark/light glassmorphism design system, responsive dashboard.
- **Phase 5 / 5.2:** Streaming RAG AI Mentor (`gemini-3.5-flash-lite`), multi-turn history, stop/retry/continue, Markdown/KaTeX, quotas (`50`/`450`).
- **Phase 6 / 6.1:** Centralized topic matching, shared `ai_quota.py`, Gemini opt-in controls across Quiz/Viva/Revision, PYQ disambiguation, Planner exam-day exclusion, Syllabus accordions, theme contrast fixes, Mentor source labels.
- **Phase 7A / 7A.1:** `DayNightToggle`, `NewtonCradleLoader`, `EyeFollow`, `DynamicIslandNav`, pre-mount dark flash fix, unified mastery classification (`MIN_QUESTIONS_FOR_STRONG = 3`), E2E login selector fix.
- **Phase 7B.1 / 7B.2:** Deformable SVG `TaffyUploadButton` (live XHR `%`), content-aware `evidence_selector.py`, unclipped mobile AI Mentor composer.
- **Phase 7C–7E.2:** Complete Blueprint drafting-paper design system across Landing, Auth, Dashboard, and all internal modules; verified connected workflows.
- **Phase 8A / 8A.1:** Academic intelligence & accuracy engine, distractor locality, empty-retrieval fixes.
- **Phase 8B / 8B.1 / 8B.2:** Intelligent Mistake Notebook (migration `3c9f1a8d42e7`), retry sessions, Smart Revision linking.
- **Phase 8C / 8C.1 / 8C.2:** Adaptive Learning Engine (migration `4d7e2b9a15c8`), PDF-only automatic adaptive generation, syllabus line-boundary segmentation fix.
- **Phase 8D / 8D.1 / 8D.2:** Intelligent Exam Priority Engine (`/api/exam-priority/*`), labeled preview configuration, cross-module `?subject_id=&topic=` navigation (`useRouteContextParams.js`), original-spelling MCQ display tokens & heading-context inheritance.
- **Phase 8E / 8E.1 / 8E.2 / 8E.3:** Intelligent Mock Exam Simulator (migration `5e8f3c1b29d4`), 5 modes, server-authoritative UTC timer, strict active-exam privacy, shared `academic_answer_evaluator.py`, real PostgreSQL 17 concurrency, and 9-subject benchmark.

- **Phase 8F.0–8F.2 — Read-Only Academic Evidence, Learning Insights & Corner Swing (`feature/exam-readiness-insights`):** Completed repository/evidence audit, `readiness_engine.py`, `learning_insights.py`, `GET /api/readiness/overview?subject_id=<id>`, `selectinload` O(1) query fix, `CornerSwingTransition.jsx`, and full verification (`171 passed, 6 skipped`, `38/38` Vitest, `36/36` Playwright E2E).
- **Phase 8F.3–8F.4A — Blueprint Readiness Dashboard, Connected Workflows & Final Verification (`feature/exam-readiness-insights`):** Implemented `/dashboard/readiness`, `ReadinessSummaryCard.jsx`, `analytics.py` canonical topic grouping (quiz-only scope preserved), topic-scoped Next Action mistake counts, `"Observed improvement"` trend wording, `MistakeNotebookSection` summary scope & race fix, `320px` mobile card containment, chronological Stages 0–5 + adaptive verification (`22/22` readiness, `173 passed, 6 skipped` backend, `44/44` Vitest, `0` ESLint errors, `2.27s` build, **`40/40` Playwright E2E in `7.8m`**).

- **Phase 8F.5 & 8G.1 — Password Strength Meter Finalization & Read-Only Database Readiness Audit (`feature/exam-readiness-insights`):** Added lazy-loaded `@zxcvbn-ts` `passwordStrength.js` with `onFocus` preload, accessible `PasswordStrengthMeter.jsx` on `/signup` (verified across all 5 strength levels `0..4`), reusable `PasswordMatchIndicator.jsx`, adaptive Scenarios A–F readiness tests (`23/23`), and a strict read-only PostgreSQL 17.12 audit + Phase 8G.2/8G.3 backup & migration plan (`174 passed, 6 skipped in 74.60s`, `53/53` Vitest in `7.19s`, `0` ESLint errors, `905ms` build, **`44 passed (8.1m)`** Playwright E2E).

## Planned Next Phase

- **Phase 8G.2 / 8G.3 — Verified Backup & Sequential Migration Application** (only after explicit user confirmation).

## Near-Term & Optional Future Polish

1. **Apply pending personal DB migrations (`3c9f1a8d42e7`, `4d7e2b9a15c8`, `5e8f3c1b29d4`)** to `ai_study_pal_v2` only after a verified backup and explicit user confirmation.
2. **Optional-choice (`OR`) branching execution** inside `MockExamsSection` (currently detected and reported in `analyze_university_pattern()`).
3. **GitHub branch consolidation (user-approved):** Merge verified feature branches when explicitly requested.
