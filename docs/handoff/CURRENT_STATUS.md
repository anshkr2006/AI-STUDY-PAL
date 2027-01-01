# AI Study Pal — Current Status

> **Last Updated:** 2027-01-01
> **Active Branch:** `main` & `fix/guest-mode-ui-and-analyzer-consistency` (synchronized)
> **Latest Completed Phase:** **Phase 8O.22 — Guest Mode UI Refinement, Analyzer Subject Consistency & Final Cleanup** (building on Phase 8O.1–8O.21)
> **Alembic Head:** `c7e2b9a4d1f0` (23 migrations, 38 tables)
> **Backup & Migration Note:** Personal `ai_study_pal_v2` was backed up with ACL restrictions & SHA-256 checksums (`Downloads\AI_Study_Pal_Database_Backup_20261230_193902`, `37` -> `38` tables, `18` users, `4` study documents intact), rehearsed on disposable PG17, and upgraded cleanly from `a4d8f2c1b9e7` to `b5e9a3d2c4f8`.

## 0000. Latest Completed Work (Phase 8O.21–8O.22 — Guest Mode UI Refinement, Analyzer Sync & Sync)

- **Compact Guest Mode Banner (`GuestModeBanner.jsx`, `DashboardPage.jsx`):**
  - Replaced the purple gradient badge and sparkles with a mint green (`#34D399`) status dot, semibold `Guest Mode` label, and session countdown.
  - Merged `GuestWorkspaceCard.jsx` (removed) into the unified segmented workspace switcher (blue `Sample Workspace` / teal `Try Your Own Materials`) while preserving quotas, data isolation, and refresh persistence.
- **Analyzer Subject-Selection Consistency (`SyllabusAnalyzerSection.jsx`, `PyqAnalyzerSection.jsx`, `analyzer-subject-sync.test.jsx`):**
  - Opening a saved Syllabus or PYQ report now synchronizes the Subject `<select>` (`#gap-subject` / `#pyq-subject`) with the fetched report's `subject_id`.
  - Switching the Subject `<select>` clears stale `activeAnalysis` from a different subject.
- **Documentation & Screenshots:** Refreshed `docs/screenshots/guest-dashboard.png` and `docs/screenshots/guest-settings-restricted.png` against isolated synthetic data and updated `README.md` test metrics.
- **Phase 8O.22 Verification:** Backend `pytest -q`: **`294 passed, 11 skipped, 3 warnings (92.40s)`**; ESLint: **`0` errors**; Vitest (`--maxWorkers=2`): **`25/25` files, `97/97` tests (`26.28s`)**; Vite build: **`905ms`**; Playwright (`guest-demo.spec.js` & `academic-workflows.spec.js` across 4 projects): **`18 passed, 6 skipped (2.6m)`**; `git diff --check` & Redacted Gitleaks: **`0` leaks**.

## 000. Latest Completed Work (Phase 8O.1–8O.5 — Memory Optimization, INT8 ONNX & 512 MiB Linux Docker)

- **Backend Memory & Lazy-Import Optimization (`embedding_service.py`, `nlp_service.py`, `guest_seed_service.py`, `google_auth_service.py`):**
  - Lazy-loaded heavyweight imports (`scikit-learn` `~82.7 MB`, `pymupdf` `~24.0 MB`, `numpy` `~12.4 MB`, `google.auth`), cutting cold idle RSS by ~50% (`218.87 MB -> 109.38 MB`).
  - Configured ONNX Runtime single-thread CPU limits (`intra_op_num_threads=1`, `inter_op_num_threads=1`, `enable_cpu_mem_arena=False`, `enable_mem_pattern=False`, `TOKENIZERS_PARALLELISM=false`), `ONNX_GRAPH_OPT_LEVEL=basic`, `ONNX_EMBEDDING_BATCH_SIZE=8`, and `ONNX_CACHE_MAX_SIZE=256`.
  - Added `_resolve_model_path()` supporting `ONNX_MODEL_FILENAME` and automatic fallback to `model_quint8_avx2.onnx` (`21.98 MB` INT8 vs `86.22 MB` FP32), reducing isolated Windows peak RSS from `311.73 MB` (FP32) to `229.79 MB` (INT8) and model load from `1867.64 ms` to `138.61 ms`.
- **Clean-Clone Docker & Gunicorn Config (`backend/Dockerfile`, `.github/workflows/linux-docker-memory-check.yml`, `scripts/linux_docker_stress.py`):**
  - Configured `MALLOC_ARENA_MAX=2`, `TOKENIZERS_PARALLELISM=false`, Gunicorn `--workers 1 --threads 4 --timeout 120 --max-requests 500 --max-requests-jitter 50`, and pinned Hugging Face `sentence-transformers/all-MiniLM-L6-v2` (`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`) INT8 download with SHA-256 verification.
  - Verified on Ubuntu Linux Docker (`--memory=512m --memory-swap=512m --cpus=1` + PostgreSQL 17): FP32 (`86.22 MB`) failed at `13 s` in `512 MiB` (passed at `768 MiB`), whereas INT8 (`21.98 MB`) **passed the full 15-minute soak, concurrency, and worker-recycling suite inside `512 MiB`** (GitHub Actions run `52904755417`).
- **Verification (Phase 8O.4–8O.5):** Phase 8I Academic Suite: **`58 passed` (FP32 `5.58s` & INT8 `5.60s`)**; Backend `pytest -q`: **`279 passed, 11 skipped (521.15s)`**; PG17: **`11 passed (33.09s)`**; ESLint: **`0` errors**; Vitest (`--maxWorkers=2`): **`23/23` (`93/93`, `176.04s`)**; Vite build: **`11.90s`**; Playwright E2E (4 projects): **`89 passed, 3 skipped (19.8m)`**; Redacted Gitleaks: **`0` leaks**.

## 00. Latest Completed Work (Phase 8N.5–8N.6 — Google Feedback Form Integration & Polish)

- **Centralized Feedback Constant (`frontend/src/config/feedback.js`):** Added `FEEDBACK_FORM_URL = "https://forms.gle/ChAinnox3MtbYWQj7"` (zero tracking parameters).
- **Three Non-Intrusive Placements (`target="_blank" rel="noopener noreferrer"`):**
  1. **Dashboard Sidebar (`Sidebar.jsx`):** `"Give Feedback"` link (`MessageSquare` icon) in both expanded and collapsed states for registered users and guests.
  2. **Landing Page Footer (`LandingPage.jsx`):** `"Feedback"` link alongside `Privacy Policy` and `Terms of Use`.
  3. **Guest Demo Exit (`DashboardPage.jsx` + `LandingPage.jsx`):** Dismissible post-exit banner with accessible blue accent (`text-accent-text`), `ExternalLink` icon, top-right mobile dismiss button, and optional `"Share Your Experience"` link (navigates before `exitGuestDemo()` clears user state so `ProtectedRoute` never interrupts exit).
- **Verification:** ESLint `0` errors, Vitest `23` files / `93` passed (incl. `feedback-integration.test.jsx`), Vite build `1.57s`, Playwright `guest-demo.spec.js` across 4 projects verified alongside loaded guest dashboard & dark/light desktop/mobile screenshots.

## 0. Latest Completed Work (Phase 8N.1–8N.4 — Email Hardening, Brevo HTTPS & Persistent Budget)

- **Concurrency & Enumeration Fixes (`auth_security_service.py`):** Handled `PendingRegistration.email` `IntegrityError` races atomically (eliminating HTTP 500s on concurrent signups) and ensured `request_password_reset()` returns `GENERIC_FORGOT_PASSWORD_MESSAGE` (`200`) on delivery/budget failures.
- **Validation & Brevo HTTPS Transport (`email_service.py`, `email_templates.py`, `routes/auth.py`, `SignupPage.jsx`):** Added `validate_email_address()` (blocking `.invalid`/`.local`/`.localhost` in production while preserving `.edu`/`.ac.in`/plus-addressing/subdomains), `BrevoHttpEmailTransport` (`POST https://api.brevo.com/v3/smtp/email`, explicit timeout, zero secret/OTP logging, no blind retries), and `render_security_verification_email()`.
- **Persistent Daily Email Budget (`EmailDailyBudget`, migration `b5e9a3d2c4f8`):** Atomic conditional SQL `UPDATE` enforcing `280` total/day (`230` signup/resend max + `50` reserved for password recovery & account security). Mailpit (`127.0.0.1:1025`) remains default for local development.
- **Phase 8N.4 Verification:** Backend `pytest -q`: **`279 passed, 11 skipped, 3 warnings in 76.00s`**; PG17 (`scripts/run-pg17-tests.ps1`): **`11 passed in 6.83s`**; ESLint: **`0` errors**; Vitest: **`22` files, `90 passed` (`12.00s`)**; Vite build: **`924ms`**; Playwright E2E (4 projects × 17 specs): **`89 passed, 3 skipped (12.4m)`**; Redacted Gitleaks: **`0` leaks** in `backend/app`, `backend/migrations`, `backend/.env.example`, `frontend/src/pages`, `README.md`, `docs/`.

## 0A. Previous Completed Work (Phase 8J–8J.3 — Guest Demo Experience, Migration & Release Sync)

- **Animated Entry Selection & Landing Integration (`EntrySelectionModal.jsx`, `EntrySelectionModal.css`, `LandingPage.jsx`):**
  - Implemented native React + GSAP `EntrySelectionModal` matching the approved `Guest-Demo.html` / `Desktop.png` layout (`How would you like to start?`, Guest demo + My account cards, owl eyes hover tracking & blink, focus trap, Escape/backdrop close, `prefers-reduced-motion` support, dark/light themes, responsive `320px–1920px`).
  - Wired automatic opening after `BlueprintIntro` / `CinematicIntro` completion when unauthenticated and not dismissed, plus a permanent `Try Demo` button in desktop & mobile landing navbars.
- **Server-Backed Ephemeral Guest Demo (`guest_seed_service.py`, `guest_service.py`, `guest_cleanup_service.py`, `routes/guest.py`, `ai_quota.py`, `auth.py`, `app/__init__.py`):**
  - Added `is_guest` + `guest_expires_at` (60-minute TTL) in migration `a4d8f2c1b9e7`, idempotent rate-limited `POST /api/guest/start`, `GET /api/guest/status`, `POST /api/guest/consent`, `POST /api/guest/exit`, and `seed_guest_workspace()` (3 synthetic courses: **Operating Systems**, **DBMS**, **Computer Networks** with PyMuPDF PDFs, syllabus/PYQ analyses, quizzes, flashcards, mistakes, and study plan).
  - Enforced server-side quotas via `check_guest_quota()` (`with_for_update()` + transaction write lock) across subjects, documents (`<= 5 MB`), quizzes (`3`), mock exams (`1`), Viva (`1`), syllabus, PYQs, planner, mentor, and revision, plus isolated `scope="guest_global"` Gemini budget (`3`/guest, `100`/day global).
  - Blocked restricted auth/profile/export/deletion/session endpoints (`403 GUEST_RESTRICTED`), auto-purged expired guests in `load_user()` (`guest_expired: true`), and ensured zero data transfer on signup/login (`GuestModeBanner.jsx`, `DashboardPage.jsx`, `Sidebar.jsx`, `App.jsx`).
- **Phase 8J.1 Verification & CLI Cleanup Hardening:**
  - Confirmed `CinematicIntro.jsx` / `IntroComparison.jsx` ("What makes us different?" + "Connected Academic Workflow") is intact and unregressed; recorded uninterrupted `loader-to-popup-uninterrupted.webm`.
  - Added idempotent `flask --app run.py cleanup-guests` CLI (and included `cleanup_expired_guests(limit=200)` in `cleanup-sessions`) for scheduled background cleanup of browser-closed expired guests without touching registered users.
  - Targeted Guest Regression (`pytest -q tests/test_phase8j_guest_demo.py`): **`8 passed in 31.09s`**.
  - Full Backend `pytest -q`: **`271 passed, 10 skipped, 3 warnings in 91.50s`**.
  - Disposable PG17 (`.\scripts\run-pg17-tests.ps1`): **`10 passed in 25.12s`** (includes `a4d8f2c1b9e7` reversible migration).
  - Frontend ESLint: **`0` errors**; Vitest (`npm test`): **`22` files (`90 passed`, `16.30s`)**; Vite build (`npm run build`): **`1.85s`**.
  - Complete Playwright E2E (`npx playwright test`, 4 projects, 17 specs): **`89 passed, 3 skipped (12.1m)`** (`3` intentional skips on non-`desktop-dark` copies of the `320px–1920px` responsive sweep).
  - Redacted Gitleaks Scan: `backend/app` **`0` leaks**; `gitleaks git --redact` (279 commits): `8` pre-existing synthetic test-fixture strings only (`0` in Phase 8J / 8J.1).
  - Evidence & security report saved in `Downloads\AI_Study_Pal_Phase8J1_Final_Verification\` (`PHASE_8J1_VERIFICATION_REPORT.md`, `loader-to-popup-uninterrupted.webm`, `screenshots/`).
- **Phase 8J.2 Backup, Rehearsal & Live Preview:**
  - Created ACL-restricted backup of `ai_study_pal_v2` (`Downloads\AI_Study_Pal_Database_Backup_20261228_183207\`, `37` tables, `17` users, `83` files, SHA-256 checksums) and verified full restore + reversible `9c5e2b7f31a8` ↔ `a4d8f2c1b9e7` migration in a disposable PG17 cluster (`17/17` users `is_guest=False`, `4/4` PDFs verified).
  - Fixed `purge_user_workspace()` in `backend/app/services/account_privacy_service.py` (`MockExamQuestion.exam_id` / `MockExamSection.exam_id` instead of `mock_exam_id`, verified `14 passed in 44.11s` across `test_phase8j_guest_demo.py` + `test_account_privacy.py`) and verified an isolated synthetic preview (`http://127.0.0.1:5175`).
- **Phase 8J.3 Final Release Verification & Migration:**
  - Upgraded personal `ai_study_pal_v2` cleanly from `9c5e2b7f31a8` to `a4d8f2c1b9e7` (`37` tables, `17/17` users `is_guest=False`, `75` PDFs, `7` avatars intact).
  - Added `scripts/cleanup-guests.ps1` (supports direct execution, `-Install`, `-Uninstall`; no scheduled task installed).
  - Added `test_registered_account_deletion_after_mock_exam_creation` in `backend/tests/test_account_privacy.py`.
  - Full Backend `pytest -q`: **`272 passed, 10 skipped, 3 warnings in 111.88s`**.
  - Disposable PG17 (`.\scripts\run-pg17-tests.ps1`): **`10 passed in 11.97s`**.
  - Frontend ESLint: **`0` errors**; Vitest (`npm test`): **`22` files (`90 passed`, `16.86s`)**; Vite build (`npm run build`): **`1.55s`**.
  - Complete Playwright E2E (`npx playwright test`, 4 projects × 17 specs): **`89 passed, 3 skipped (12.6m)`**.
  - Redacted Gitleaks Scan: `backend/app` & `backend/migrations`: **`0` leaks**.
  - **Remaining Limitations / Next Step:** Schedule `.\scripts\cleanup-guests.ps1` every 15–30 minutes in production, and configure real operator contact info on `/privacy` and `/terms` before public hosting.

## 0A. Previous Completed Work (Phase 8I.10 — Final OR Verification & GitHub Backup)

- **Interactive `OR` Alternative UI & Non-Double-Counting Fix (`MockExamsSection.jsx`, `mock_exam.py`, `mock_exam_engine.py`):** Added `or_selected` / `or_standby` active response flags, `OR · Option A/B` badges, interactive `Internal Choice (OR)` banner & palette indicators with draft preservation and refresh resume, `university_pattern` OR pairing in `create_and_start_mock_exam()`, and exact included-question `max_marks` calculation in `finalize_attempt()` (preventing double subtraction of OR marks).
- **Phase 8I.10 Targeted Verification & Phase 8I.9 Full Regression:**
  - Targeted backend `pytest -q tests/test_phase8i9_final_verification.py tests/test_mock_exams.py`: **`7 passed in 4.18s`** (Phase 8I.9 full suite: **`263 passed, 9 skipped in 46.10s`**; PG17: **`9 passed in 6.60s`**).
  - Frontend ESLint: **`0` errors**; Vitest (`npm test`): **`21/21` files (`88/88` tests, `11.52s`)**; Vite build: **`990ms`**.
  - Playwright `e2e/mock-exams.spec.js` (`desktop-dark` & `mobile-light`): **`4/4` passed (`48.8s`)**, verifying OR identification, draft-preserving switching, refresh resume, `0.8 / 4` non-double-counted scoring, and sanitized screenshots (`Downloads\AI_Study_Pal_Phase8I10_Final_Backup\screenshots\`).
  - **Remaining Limitations:** Offline descriptive grading uses deterministic evidence alignment (not full semantic reasoning without opt-in Gemini); `university_pattern` pairs the first two descriptive items per section when internal choices are detected rather than arbitrary multi-choice groups.
  - **Next Planned Step:** **Phase 8J — Guest Demo implementation** (isolated non-persistent guest preview).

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
- **Portable Context:** Added consolidated [`AI_PROJECT_HANDOFF.md`](./AI_PROJECT_HANDOFF.md).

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
