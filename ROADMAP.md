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

- **Phase 8F.5 & 8G.1 — Password Strength Meter Finalization & Read-Only Database Readiness Audit:** Added lazy-loaded `@zxcvbn-ts` `passwordStrength.js` with `onFocus` preload, accessible `PasswordStrengthMeter.jsx` on `/signup`, reusable `PasswordMatchIndicator.jsx`, and adaptive Scenarios A–F readiness tests (`23/23`).
- **GSAP Landing V2, Official ASP Brand Identity & Phase 8G.2/8G.3 Database Finalization:** Implemented feature-flagged (`VITE_LANDING_V2_ENABLED`) 7-scene GSAP introduction, Concept 03 `ASP` negative-space monogram (`AspLogo.jsx`, `BrandLogo.jsx`, static PNG/ICO/SVG assets), restored standalone `EyeFollow` with password-focus closure, `768px`/`820px` tablet navbar fix, UI copy cleanup, and verified `pg_dump` backup + rehearsal + sequential Alembic upgrade to `5e8f3c1b29d4`.
- **Phase 8H.1–8H.3B — Secure Email OTP, Password Recovery & Continue with Google (`6f9a2d4c81e3`, `7a3c9e5d10f2`):** Implemented Mailpit/TLS SMTP email service, keyed-HMAC 6-digit signup OTP challenges, 256-bit single-use password reset digests, `session_version` cross-browser revocation, Google Identity Services popup sign-in with `google-auth` ID-token verification, single-use session nonce, explicit password-confirmed account linking (`external_auth_identities`), production `_validate_security_config` hardening, and verified `pg_dump` backups + migrations.
- **Phase 8H.4–8H.4B — Profile & Account Settings (`8b4d1f6a20c9`):** Implemented `/dashboard/settings` Personal details & Sign-in/security cards, Pillow WebP avatar crop/EXIF-strip storage (`backend/instance/avatars/`), existing-email OTP verification, Change/Set Password (with fresh verification for Google-only accounts), Google disconnect with `with_for_update()` last-login-method protection, accessible dialog focus trapping, and unsaved changes guards.
- **Phase 8H.5–8H.5B — Active Sessions & Device Management (`9c5e2b7f31a8`):** Implemented server-backed `AuthSession` model & migration, strict `load_user` validation (preserving remember-me restoration across ordinary session cookie removal while enforcing server-side revocation/expiry), `GET /api/auth/sessions`, `POST /api/auth/sessions/<id>/revoke`, `POST /api/auth/sessions/revoke-others`, `DevicesSessionsCard.jsx` (`createPortal` confirmation dialogs, localized date+time, `320px+` layout), code-aware HTTP 401 remote logout detection, bounded `flask cleanup-sessions` CLI, and `scripts/run-pg17-tests.ps1`. Verified `pg_dump` backup and authorized `ai_study_pal_v2` upgrade to `9c5e2b7f31a8` (`37` tables).
- **Phase 8H.6–8H.6B — Account Deletion, Data Export & Privacy Controls:** Implemented `account_privacy_service.py` (fresh-verified ZIP data export excluding credentials, explicit leaf-to-root DB deletion before file cleanup, durable `.pending-account-cleanup` crash-recovery journal, `retry_pending_privacy_deletions()` in `flask cleanup-sessions`), `DataPrivacyCard.jsx`, `DangerZoneCard.jsx`, and public `/privacy` & `/terms` draft pages.

- **Phase 8I.1–8I.10 — Academic Intelligence, Question Quality, Evaluation, Mastery, Syllabus/PYQ, Mentor/Viva, Interactive Mock Exam `OR` & Final Verification (`feature/academic-content-grounding`):** Completed offline content cleaning (`content_cleaner.py`), Question Generation V2 (`academic_fact_extractor.py`, `distractor_engine.py`, `numerical_question_engine.py`), Unified Answer Evaluation + deterministic math (`academic_answer_evaluator.py`, `math_answer_evaluator.py`), Independent Mastery & Trajectory Detection (`weakness_engine.py`, `adaptive_learning.py`), Syllabus/PYQ precision & deduplication, Multi-turn Mentor & Adaptive Viva, Interactive Mock Exam `OR` alternatives (`MockExamsSection.jsx` + `mock_exam_engine.py`) & Readiness alignment, and full verification.

## Planned Next Phase

- **Phase 8J — Guest Demo Implementation:** Isolated non-persistent/sandboxed guest preview.

## Near-Term & Optional Future Polish

1. **Multi-choice (>2) OR alternative groups** in `MockExamsSection` and `mock_exam_engine.py`.
2. **Offline semantic paraphrase expansion** for descriptive grading when Gemini opt-in is disabled.
3. **GitHub branch consolidation (user-approved):** Merge verified feature branches when explicitly requested.
