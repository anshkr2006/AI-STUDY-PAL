# AI Study Pal V2 — Current Status

> **Last Updated:** 2026-12-27  
> **Active Branch:** `feature/academic-content-grounding` (checkpointed from `main` @ `58413a8`)  
> **Latest Completed Phase:** **Phase 8I.4A — Answer Evaluation Accuracy Corrections** (Phase 8I.2–8I.4A checkpoint)  
> **Alembic Head:** `9c5e2b7f31a8` (20 migrations; no schema changes in Phase 8I.1–8I.4A; personal `ai_study_pal_v2` untouched at `9c5e2b7f31a8`)  
> **Backup & Migration Note:** Personal `ai_study_pal_v2` was backed up (`Downloads\AI_Study_Pal_Database_Backup_20261226_125519`) and migrated to `9c5e2b7f31a8` in Phase 8H.5B. All Phase 8I.1–8I.4A work used isolated synthetic documents and temporary SQLite storage.

## 0. Latest Completed Work (Phase 8I.4A — Answer Evaluation Accuracy Corrections)

- **Contradiction & Entity-Relationship Verification (`academic_answer_evaluator.py`):** Added `_extract_known_entities` for non-uppercase/multi-word compared entities (`Compare X and Y` / `X vs Y`) and non-word boundary matching (`LL(1)`, `LR(1)`); fixed earliest-entity clause attribution (`TCP` vs `SYN-ACK`); expanded `_ANTONYM_PAIRS` (`at least`/`at most`, `fixed`/`variable`, `minimum`/`maximum`, `greater than`/`less than`, `required`/`prohibited`, `ignores`/`ensures`, `never zero`/`equals zero`, `release`/`absorb`, `even`/`odd`); added self-contradiction & dual-antonym order guards; expanded `_NEG_RE` (`\bno\s+[a-z]{3,}`) and `_REAL_VERB_RE`.
- **Fair Paraphrase, Rubric, Math & Feedback Fixes (`academic_answer_evaluator.py`, `math_answer_evaluator.py`):** Preserved multi-word list items (`"hold and wait"`); tuned neural paraphrase floor (`vec_sim >= 0.52 and concept_recall >= 0.18`); reduced unordered set extra-wrong penalty (`0.15`), generalized unordered set handling to `roots`/`solutions`, and added symbolic polynomial/expression comparison (`3x^2 + 4` vs `x^2 + 4`); cleared `missing_concepts = []` when `score_10 >= 9.5`.
- **Verification Results:**
  - Full backend `pytest -q`: **`244 passed, 9 skipped in 87.31s`** (`test_evidence_intelligence.py` `17/17`, `test_phase8i4_answer_evaluation.py` `6/6`, `test_academic_evaluator.py`, `test_viva.py`, `test_mock_exams.py`).
  - Phase 8I.4A Unchanged 102-Case Benchmark (`Downloads\AI_Study_Pal_Phase8I4A_Final_Evaluation\FINAL_EVALUATION_REPORT.md`): ONNX **`98/102` (`96.1%`, MAE `0.038`, `0` FP, `0` FN, `18/18` math, `0` Viva/Mock divergences)**; TF-IDF **`97/102` (`95.1%`, MAE `0.072`, `0` FP, `0` FN, `18/18` math)**.
  - Fresh 32-Case Holdout: ONNX **`30/32` (`93.8%`, `4/4` partial, `6/6` math)**; TF-IDF **`28/32` (`87.5%`, `4/4` partial, `6/6` math)**; Exact-reference `missing_concepts == []` validation: **`24/24` (`100%`)**.
  - **Remaining Limitations:** Brief partial definitions (`[20]` `8.1`, `[36]` `8.8`, `[76]` `7.2`), TF-IDF lexical-gap paraphrases (`[84]` `6.6`, `[86]` `2.1`, `[97]` `5.8`, `[H09]` `5.7`, `[H21]` `2.4`), and holdout `[H02]`/`[H06]` acronym/swap edge cases remain out-of-band.
  - **Next Planned Step:** **Phase 8I.5 — Adaptive Learning and Genuine Mastery** (`distinct_question_ids` guard, trajectory-aware difficulty) & PYQ/Syllabus precision.

## 1. Latest Completed Work (Phase 8H.6 — Account Deletion, Data Export & Privacy Controls)

- **Backend Privacy, Export & Account Deletion (`services/account_privacy_service.py`, `routes/auth.py`):**
  - Audited all 37 tables and storage paths (`document_path(user_id, stored_filename)`, legacy root `UPLOAD_FOLDER / stored_filename`, and `resolve_avatar_path`).
  - Added `POST /api/auth/account/export-otp` (`PURPOSE_DATA_EXPORT_OTP = "data_export_otp"`) and `POST /api/auth/account/export` returning a sanitized ZIP (`manifest.json` schema `1.0`, JSON exports, original PDFs, avatar) with `Cache-Control: no-store, private`, immediate temp-ZIP cleanup, and zero sensitive auth fields (`password_hash`, `credential_digest`, `auth_secret`, `otp_hmac`, `token_digest`, `provider_subject`).
  - Added `GET /api/auth/account/deletion-summary`, `POST /api/auth/account/delete-otp` (`PURPOSE_ACCOUNT_DELETE_OTP = "account_delete_otp"`), and `POST /api/auth/account/delete` requiring fresh password or purpose-scoped OTP/Google re-auth, explicit acknowledgement, and typing `DELETE`. Performs atomic leaf-to-root DB deletion (`with_for_update()` + `User` row delete check) before post-commit file deletion with `.pending-delete` quarantine and `retry_pending_privacy_deletions()`. Clears session & remember-me cookies.
- **Frontend Data & Privacy, Danger Zone & Legal Pages (`DataPrivacyCard.jsx`, `DangerZoneCard.jsx`, `SettingsSection.jsx`, `PrivacyPolicyPage.jsx`, `TermsOfUsePage.jsx`, `App.jsx`, `LandingPage.jsx`, `SignupPage.jsx`, `api/client.js`, `AuthContext.jsx`):**
  - Moved `external_ai_consent` out of Study Preferences into dedicated `DataPrivacyCard` (no duplication), with Download My Data modal and `/privacy` + `/terms` links.
  - Added `DangerZoneCard` with 2-step accessible deletion modal (summary counts, Download My Data shortcut, fresh verification, `DELETE` confirmation, `/login` redirect with confirmation banner).
  - Added public `/privacy` and `/terms` draft pages (clearly marked for operator review before public deployment) linked from landing footer, signup, and settings.
- **Verification Results:**
  - Backend `pytest -q`: **`222 passed, 9 skipped in 47.97s`** (`6/6` in `tests/test_account_privacy.py`, including durable crash-recovery journal & zero-external-AI mock verification; `9` skipped are opt-in PG tests when `STUDY_PAL_TEST_POSTGRES_URL` is unset).
  - Disposable PG17 (`scripts/run-pg17-tests.ps1`): **`9 passed in 11.65s`** (including `test_postgres_account_export_and_deletion_isolation`).
  - Frontend ESLint: **`0` errors**; Vitest: **`21/21` files (`87/87` tests, `14.20s`)**; Vite production build: **`1.85s`**.
  - Playwright E2E (all 4 projects × all specs = `80` tests): **`76 initial passes + 4 successful reruns after selector correction`** (`80/80` passing across `desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light`).
  - Visual evidence saved in `Downloads\AI_Study_Pal_Phase8H6A_Final_Privacy` (sanitized previews in `docs/images/data-privacy.png` and `docs/images/account-deletion-summary.png`).
  - **Remaining Production Requirements:** Configure operator contact details and review draft copy on `/privacy` and `/terms` before public hosting; optionally schedule `flask --app run.py cleanup-sessions` for periodic stale-session and pending-file pruning.
  - **Next Planned Focus:** Academic intelligence, question quality, learning accuracy, and AI evaluation.

- **Server-Backed Sessions (`models/auth_security.py`, `migrations/versions/9c5e2b7f31a8_add_auth_sessions_table.py`, `services/session_service.py`, `app/__init__.py`, `routes/auth.py`, `services/auth_security_service.py`):**
  - Added `AuthSession` (`public_id`, `user_id` FK `ondelete="CASCADE"`, SHA-256 `credential_digest`, coarse `browser_name`/`os_name`/`device_category`, `auth_method`, `is_remembered`, UTC timestamps, throttled `last_activity_at`, `revoked_at`, `revocation_reason`) and reversible Alembic migration `9c5e2b7f31a8`.
  - Updated `login_manager.user_loader` and `User.get_id()` to strictly validate `AuthSession` (`auth_sid` + `auth_secret`), supporting `remember_token` restoration across ordinary `session` cookie removal (preserving non-fresh `login_fresh() == False`) while rejecting unverifiable legacy cookies and revoked/expired sessions (`401`).
  - Integrated session creation/revocation across `/login`, `/google/callback`, `/logout` (preserving CSRF token across same-browser logout), `complete_password_reset` (revokes all), `/change-password` (revokes others & rotates current credential), and added `GET /api/auth/sessions`, `POST /api/auth/sessions/<session_id>/revoke`, and `POST /api/auth/sessions/revoke-others`.
  - **Cleanup Policy:** Automatic per-user stale cleanup (`cleanup_stale_sessions_for_user`) runs opportunistically during new logins; manual/cron global cleanup runs in bounded batches via `flask --app run.py cleanup-sessions` (`cleanup_stale_auth_sessions(batch_size=500)`). Neither deletes active sessions.
- **Frontend Remote Logout, Google Challenge Cache Hardening & UI (`AuthContext.jsx`, `api/client.js`, `ProtectedRoute.jsx`, `LoginPage.jsx`, `DevicesSessionsCard.jsx`, `SettingsSection.jsx`):**
  - Added `googleChallengeEpochRef` + `expires_at` invalidation in `AuthContext.jsx` across login, Google login, logout, password reset/change, and remote sign-out.
  - Added code-aware remote revocation detection on `401` responses (ignoring operation-specific errors like `invalid_current_password`), tab focus/`visibilitychange` revalidation, and full-page reload recovery (`asp_had_session` in `sessionStorage`), redirecting to `/login` with `"You've been signed out of this session."`.
  - Built `DevicesSessionsCard.jsx` (current session badge, device icons, auth method, localized sign-in date + time, `"Last active ..."` wording, current-session-only note, `createPortal` confirmation dialogs using `useAccessibleDialog`, `scroll-mt-24`, `320px+` responsive layout) mounted in `SettingsSection.jsx`.
- **Verification Results:**
  - Backend `pytest -q`: **`216 passed, 8 skipped in 73.62s`** (`7/7` in `tests/test_sessions.py`; the `8` skipped are opt-in PostgreSQL tests when `STUDY_PAL_TEST_POSTGRES_URL` is unset).
  - Disposable PG17 (`scripts/run-pg17-tests.ps1`): **`8 passed in 11.39s`** (`test_postgres_integration.py` + `test_mock_exam_postgres_concurrency.py`, including `8b4d1f6a20c9` ↔ `9c5e2b7f31a8` roundtrip and concurrent revocation).
  - Frontend ESLint: **`0` errors**; Vitest: **`20/20` files (`84/84` tests, `17.57s`)**; Vite production build: **`1.49s`**.
  - Playwright E2E across `desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light`: **`76 passed (10.5m)`** (`active-sessions.spec.js` `4/4` + all regression suites).
  - Visual evidence & walkthrough saved in `Downloads\AI_Study_Pal_Phase8H5_Active_Sessions` (sanitized screenshot in `docs/images/devices-sessions.png`).

## 2. Previous Completed Work (Phase 8H.4 — Profile & Account Settings)

- **Backend Avatar & Profile Services (`avatar_service.py`, `profile_service.py`, `routes/auth.py`, `migrations/versions/8b4d1f6a20c9_add_user_avatar_fields.py`):**
  - Added `AVATAR_UPLOAD_FOLDER` (`backend/instance/avatars`), `MAX_AVATAR_BYTES` (`5 MB`), and `Pillow==13.0.0` re-encoding (`JPEG`/`PNG`/`WebP` magic check, SVG/executable rejection, `MAX_IMAGE_PIXELS=25M`, `ImageOps.exif_transpose`, EXIF/GPS metadata stripping, `<=512x512` WebP output, random `avatar_<hex>.webp` filenames, safe old-file cleanup).
  - Added `GET/PATCH /api/auth/profile` (Unicode name validation), `POST/DELETE /api/auth/avatar`, `GET /api/auth/avatar/<int:user_id>` (ownership enforced), `POST /api/auth/verify-existing-email/send` & `/confirm` (`PURPOSE_EXISTING_EMAIL_OTP`), `POST /api/auth/change-password` (supports Set Password for Google-only accounts, bumps `session_version` while refreshing current session), and `POST /api/auth/google/disconnect` (`with_for_update()` last-login-method protection).
- **Frontend Profile & Settings UI (`Avatar.jsx`, `AvatarCropDialog.jsx`, `PersonalDetailsCard.jsx`, `VerifyExistingEmailDialog.jsx`, `ChangePasswordDialog.jsx`, `GoogleAccountSettings.jsx`, `SecuritySettingsCard.jsx`, `ProfileSettingsSection.jsx`, `SettingsSection.jsx`, `DashboardHeader.jsx`, `Sidebar.jsx`, `DashboardPage.jsx`, `AuthContext.jsx`, `api/client.js`):**
  - Added `"Profile & Settings"` to `DashboardHeader` dropdown and `Sidebar` footer/mobile account menu, `Avatar` with initials fallback across header/sidebar/settings, circular pan/zoom crop dialog, unsaved name guard, email verification OTP dialog, password change/set dialog reusing `PasswordStrengthMeter` & `PasswordMatchIndicator`, and Google account connect/disconnect controls.
- **Verification Results:**
  - Backend `pytest -q`: **`209 passed, 7 skipped in 142.75s`** (`8/8` in `tests/test_profile_settings.py`; the `7` skipped are opt-in PG17 tests when `STUDY_PAL_TEST_POSTGRES_URL` is unset).
  - Disposable PG17 (`initdb`/`pg_ctl`): **`7 passed in 9.09s`** (`test_postgres_integration.py` + `test_mock_exam_postgres_concurrency.py`) + `7a3c9e5d10f2` ↔ `8b4d1f6a20c9` upgrade/downgrade rehearsal & concurrent Google disconnect/avatar checks.
  - Frontend ESLint: **`0` errors**; Vitest: **`19/19` files (`78/78` tests, `12.31s`)**; Vite production build: **`1.55s`**.
  - Playwright E2E (all specs × 4 projects = `72` tests): **`72 passed (16.1m)`** across `desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light`.
  - Gitleaks (`v8.24.2`): **`0` findings** across all `33` uncommitted non-ignored files (`8` historical findings are synthetic test strings only).
  - Sanitized screenshots & `walkthrough_phase8h4b.webm` saved in `Downloads\AI_Study_Pal_Phase8H4_Profile_Settings`.

## 2. Previous Completed Work (Phase 8F.5 Finalization & Phase 8G.1 Audit)

- **Lazy-Loaded Client-Side Estimator (`frontend/src/utils/passwordStrength.js`):** Uses `@zxcvbn-ts/core`, `@zxcvbn-ts/language-common`, and `@zxcvbn-ts/language-en` via `ZxcvbnFactory` (singleton dynamic `import()`, zero initial-bundle increase to `index.js`, zero network calls, advisory only). Preloads on signup password `onFocus` (`PasswordField.jsx` / `SignupPage.jsx`), incorporates `name`/`email` user inputs, and handles load failures gracefully.
- **Accessible Strength Meter & Confirmation Indicator (`PasswordStrengthMeter.jsx`, `PasswordMatchIndicator.jsx`, `PasswordField.jsx`, `SignupPage.jsx`):** Continuous `6px` rounded bar verified across all 5 `@zxcvbn-ts` levels (`0` Very Weak `20%` `bg-rose-500` → `1` Weak `40%` `bg-orange-500` → `2` Fair `60%` `bg-amber-500` → `3` Strong `80%` `bg-green-500` → `4` Very Strong `100%` `bg-emerald-500`), `role="meter"` (`aria-valuemin/max/now/text`), polite level-change announcements, `motion-safe` 250ms transitions + `motion-reduce:transition-none`, `aria-describedby` wiring, and reusable `PasswordMatchIndicator` (no confirm/reset/change-password flows exist in the app yet). Login page remains untouched.
- **Adaptive Evidence Eligibility Verification (`backend/tests/test_readiness.py`):** Added `test_adaptive_evidence_scenarios_a_through_f` verifying exact numerators/denominators across new adaptive questions (`is_identical_retry=False`), excluded identical retries (`is_identical_retry=True`), unsubmitted adaptive items, repeated exposures, skipped quiz responses, and cross-subject isolation (`23/23` readiness tests passing).
- **Phase 8G.1 Read-Only Database Readiness Audit:** Executed a strict `SET TRANSACTION READ ONLY` audit confirming PostgreSQL 17.12 compatibility, matching `pg_dump` / `pg_restore` 17.12 binaries, and purely additive pending migrations (`3c9f1a8d42e7`, `4d7e2b9a15c8`, `5e8f3c1b29d4`). Prepared Phase 8G.2/8G.3 backup-and-migration plan without modifying database state.

- **Dashboard Topic Canonicalization (`backend/app/routes/analytics.py`):** Canonicalized `QuizAttempt.topic_name` against each subject's latest `SyllabusTopic` list via `resolve_topic_name` (when `status in ("exact", "matched")`), preserving quiz-only scope (`quiz_accuracy`), user/subject boundaries, and original DB records. (Plural vs singular alias gaps like `"Karnaugh Maps"` vs `"K-Map"` under `auto_threshold = 0.72` remain documented as future `topic_matcher.py` policy work.)
- **Next Action & Trend Wording (`backend/app/services/learning_insights.py`):** Topic-scoped unresolved mistake counts (`"You have 3 unresolved mistakes in this topic (8 across this subject)."`) and `"Observed improvement in ..."` trend titles.
- **Mistake Notebook, Mobile Layout & Header Polish (`MistakeNotebookSection.jsx`, `ReadinessSection.jsx`, `TopicOverview.jsx`, `RecommendedActionCard.jsx`, `DashboardHeader.jsx`, `ReadinessSummaryCard.jsx`):** Added `"Account-wide summary (all subjects & topics)"` scope header, fixed `subjectsReady` route-context race, added `grid-cols-1 min-w-0` + `whitespace-normal` button wrapping so `320px` mobile Next Action & Topics fit inside card boundaries, compact `320px` header sizing, and deterministic `selectFeaturedSubject()` on `AnalyticsOverview`.
- **Chronological Stages 0–5 & Adaptive Verification:** Verified `9/15` -> `10/15` (`66.7%`) -> `Karnaugh Maps` retry (`7` unresolved, `1` improving) -> Smart Revision (`0` due) -> actual non-retry Adaptive Practice (`Gray Code Conversion`, `35` -> `36` readiness answered while Dashboard `quiz_accuracy` stayed `77.1%` quiz-only) -> Mock isolation (`5/11` = `45.5%`). Generated `Downloads\AI_Study_Pal_Phase8F_Final_Verification.pdf` (`14` pages).

- **Personalized Learning Insights (`backend/app/services/learning_insights.py`):** Added deterministic, offline `preparation_summary`, `learning_trends` (non-overlapping same-topic, same-difficulty quiz batches `>= 2` answered Qs, `+/-15.0%` heuristic threshold), prioritized `learning_insights` (capped at `5`), and single non-mutating `recommended_action` (using only verified `useRouteContextParams` routes) to `GET /api/readiness/overview?subject_id=<id>`.
- **Corner Swing Page Transition (`frontend/src/components/blueprint/CornerSwingTransition.jsx`, `index.css`, `DashboardPage.jsx`, `MockExamsSection.jsx`):** Implemented scoped `document.startViewTransition` (`dashboard-content`) rotating outgoing dashboard content clockwise around `0% 0%` (`0deg -> 94deg`, `540ms` desktop / `400ms` mobile, `cubic-bezier(0.76, 0, 0.24, 1)`), keeping Sidebar & Header stationary, scoping `view-transition-name` strictly to `html.dashboard-swing-active` so mobile drawers stay above `z-20` headers, and bypassing during initial load, same-route query updates, `prefers-reduced-motion`, and active timed mock exams.

- **Read-Only Readiness Engine (`backend/app/services/readiness_engine.py`):** Added `compute_subject_readiness(user_id, subject_id, now=None)` aggregating syllabus coverage (`round(mean(coverage_score) * 100, 1)`), assessment breadth (`assessed_syllabus_topics`, `sufficiently_assessed_topics` requiring `>=3` distinct questions), practice evidence (`qualifying_questions`, `distinct_question_count` via `compute_question_fingerprint`, `excluded_identical_retries`, `unanswered_count`, `denominator_policy: "qualifying_questions_includes_unanswered_quiz_responses"`), topic mastery (`weakness_engine.classify_mastery_status`), subject-scoped Mistake Notebook (`reopened_count: None` where history cannot prove reopen events), revision (`due_cards = overdue_cards + due_today_cards`), finalized-only Mock Exam summary (never calling `finalize_attempt` or `check_and_finalize_if_expired`), PYQ context, `evidence_availability`, and `data_limitations`.
- **Protected Read-Only API (`backend/app/routes/readiness.py`):** Mounted `GET /api/readiness/overview?subject_id=<positive_id>` under `/api/readiness` (`401` unauthenticated, `400` missing/invalid/duplicate `subject_id`, `404` missing/unowned subject, strict allowlisted response).
- **Phase 8F.1A Evidence Integrity & N+1 Fix (`readiness_engine.py`, `adaptive_learning.py`):** Added answered-only accuracy (`answered_accuracy_percent`), `distinct_answered_question_count`, `repeated_answered_exposure_count`, `unverifiable_answered_count`, chronological `first_response_*` diagnostics (with `first_response_ambiguous_count` for equally timed conflicting responses), `mastery_supported_by_distinct_evidence` corroboration, answered-only breadth (`assessed_syllabus_topics` excludes blank-only), and `selectinload(QuizAttempt.responses)` in `adaptive_learning.py` (collapsing 250-attempt query count from `271` to flat `22` O(1) queries).
- **Non-Mutation & Isolation (`backend/tests/test_readiness.py`):** Verified **`17 passed in 8.70s`** including SQLAlchemy `before_cursor_execute` zero-write assertion, N+1 regression test (`5` vs `50` attempts), time-boundary checks, and recursive sentinel privacy checks.

- **Descriptive Rubric Calibration (`mock_exam_engine.py`):** Expanded descriptive context (`max_sentences=4/6`) so core definitions aren't clipped (DECA SRAM/DRAM moved naturally from `2.2/4` → `2.72/4`), filtered generic stop-concepts (`data`, `inside`, `made`, `retains`), added dimension marks breakdown, `covered_concepts`, `missing_concepts`, `suggested_improvement`, and `evidence_sufficiency`.
- **Honest MCQ Labeling (`quiz_generator.py`):** Verbatim cloze questions now display `"Technical cloze (definition/comparison/cause & effect/context)"` instead of `"Applied concept"`.
- **University Pattern Evidence (`mock_exam_engine.py`):** Added duplicate question detection, objective vs descriptive distribution, and explicit `OR` internal-choice notice.
- **Exam UX & Results (`MockExamsSection.jsx`):** Non-repeating 5m/1m timer warnings, online/offline save indicators, explicit palette legend (`Ans+Rev`), optional student-initiated fullscreen toggle, Section-wise & Topic-wise breakdown, and `Print / Save PDF`.

- **Offline MCQ Quality Pipeline (`evidence_selector.py`, `quiz_generator.py` — Phase 8D.2):**
  - Replaced stemmed `tokenize_keywords()` distractor pool with `_extract_display_terms()` preserving **original source spelling** (eliminates `"processe"`, `"spontaneou"`, `"cycl"`).
  - Expanded `_GENERIC_CLOZE_WORDS` to reject prepositions, determiners, auxiliaries, generic adverbs, and discourse verbs (eliminates `"against"`).
  - Added conservative heading-based section inheritance (`_extract_heading_section_sentences`) stopping at the next heading/blank line so adjacent topics never bleed (`DBMS Normalization` went from `[]` → `2` grounded MCQs; `OS Deadlocks` honestly abstains on 4-sentence sparse notes).
- **Cross-Module Contextual Navigation (`useRouteContextParams.js` — Phase 8D.2):**
  - Wired `?subject_id=&topic=` safely into `AdaptivePracticeSection`, `MistakeNotebookSection`, `QuizzesSection`, `RevisionSection`, `MaterialsSection`, and `PlannerSection` (ignores invalid/unauthorized IDs, preserves manual edits, zero auto-started sessions).
- **Priority Explanation Visibility (`ExamPrioritiesSection.jsx` — Phase 8D.2):** Gentle reduced-motion-aware `scrollIntoView` when expanding `"Why this priority?"`.

- **Syllabus Topic Segmentation (`nlp_service.py`, `109a561`):** Fixed `flush_summary()` newline flattening so adjacent topics stay separate while preserving numeric terms (`8085`, `Excess-3`, `BCNF`, `RAID 5`, `4-bit adder`).
- **Exam Priority Engine Audit & Fixes (`exam_priority_engine.py`, `a2f80b4` + Phase 8D.1):**
  - Aligned `PyqQuestion` imports and fields (`app.models.pyq`, `exam_year`, `repeat_group_id`, `topic_name`).
  - Fixed combined independent accuracy to blend both `quiz_correct + adaptive_independent_correct` over `quiz_total + adaptive_independent_total`.
  - Removed `+0.20` overlap bonus so a single wrong quiz answer is never double-counted via both `weakness_part` and `MistakeRecord`.
  - Re-normalized active weights when a subject has zero analyzed PYQs (`pyq_available: false`) so missing papers do not unfairly suppress priority.
- **Exam Configuration Usability (`ExamPrioritiesSection.jsx`):** Added persistent accessible `<label htmlFor>` labels with units for all 6 controls (`Subject`, `Exam date`, `Daily study hours`, `Revision reserve`, `Max exam marks`, `Target marks`), client-side validation, temporary-preview notice, and contextual `?subject_id=&topic=` action links.
- **Verified Root Causes of Phase 8D PDF Notes:**
  - `Unit 1: Semiconductor Memories / Moore and Mealy Machines` came strictly from the synthetic capture fixture in `capture_phase8d.mjs`, not extraction logic (verified with valid 3-unit DECA syllabus test).
  - Desktop `15h` vs mobile `"Set exam date for budget"` was caused by component unmount resetting local temporary preview `examDate` state when navigating back.
- **Portable Context:** Added consolidated [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md) (also copied to Windows Downloads outside Git).

## 2. Latest Verified Test Results (Phase 8F.5 Finalization)

| Suite | Result |
|---|---|
| Full Backend pytest (`pytest -q`) | **`174 passed, 6 skipped in 74.60s`** (`23/23` readiness tests incl. Scenarios A–F; `STUDY_PAL_TEST_POSTGRES_URL` unset) |
| Isolated PostgreSQL 17.12 (`Phase 8E.3`) | **`6 passed in 5.85s`** (not re-run in Phase 8F.5; no schema/migration changes) |
| Frontend ESLint / Vitest / Build | **`0` errors / `14/14` (`53/53`, `7.19s`) / `905ms`** (`index` `356.87 kB`, lazy `@zxcvbn-ts` chunks) |
| Complete Playwright E2E (all 10 specs × 4 projects = 44 tests) | **`44 passed (8.1m)`** (`desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light`) |
| Visual Evidence (`Downloads\Phase8F5_Final_Verification`) | **12-page PDF + WebM live-typing demo + `reconciliation.json`; 5/5 strength tiers & `320/390/768px` zero overflow** |

## 3. Known Limitations (Honest)

1. Personal `ai_study_pal_v2` database has **not** yet been migrated to `3c9f1a8d42e7` or `4d7e2b9a15c8`.
2. Exam Priority scores are explainable **heuristics**, never calibrated probabilities of exam appearance.
3. `PyqQuestion` stores a single `topic_name` per existing schema rather than multi-topic arrays.
4. Offline MCQ cloze blanking (`quiz_generator.py`) can occasionally select prepositions or truncated stems on sparse/short synthetic notes (observed in Data Structures `"against"` and Thermodynamics `"processe"`/`"spontaneou"`), and honestly returns `[]` when short notes lack direct topic wording (observed on 4-sentence DBMS/OS fixtures).
5. Target routes (`/dashboard/adaptive`, `/dashboard/mistakes`, `/dashboard/revision`, `/dashboard/materials`, `/dashboard/planner`) receive `?subject_id=&topic=` from Exam Priorities, ready for future deep-link pre-filtering polish.

## 4. Exact Next Step

- **Optional Future Polish:** Confirm-password / password-reset UI flows and Mock Exam `OR` branching execution.
