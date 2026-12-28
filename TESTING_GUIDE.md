# AI Study Pal V2 — Testing & Verification Guide

## 1. Local Environment Paths (Windows)

This repository (`AI-Study-Pal-V2-glass-v4`) does **not** have a local `backend/venv`. Use the sibling virtual environment:

- **Python / pytest executable:** `..\AI-Study-Pal-V2\backend\venv\Scripts\python.exe` (and `pytest.exe` in the same folder)
- **System Chrome (Playwright):** `C:\Program Files\Google\Chrome\Application\chrome.exe`

Never print, copy, or commit `.env` values (`DATABASE_URL`, `SECRET_KEY`, `GEMINI_API_KEY`).

## 2. Starting Dev Servers

Backend (`http://127.0.0.1:5000`):
```powershell
Set-Location backend
& "..\..\AI-Study-Pal-V2\backend\venv\Scripts\python.exe" run.py
```

Frontend (`http://localhost:5173`):
```powershell
Set-Location frontend
npm run dev
```

Local Email Testing (Mailpit SMTP `127.0.0.1:1025`, Inbox UI `http://127.0.0.1:8025`, zero external forwarding):
```powershell
& ".\scripts\start-mailpit.ps1"
```

Health checks:
- Backend: `GET http://127.0.0.1:5000/api/health` → `200 OK`
- Frontend: `GET http://localhost:5173/` → `200 OK`

Maintenance CLI (cleans up long-expired/revoked `auth_sessions` in bounded batches and retries any pending post-deletion file cleanups):
```powershell
Set-Location backend
& "..\..\AI-Study-Pal-V2\backend\venv\Scripts\flask.exe" --app run.py cleanup-sessions
```

## 3. Backend Tests (Pytest)

Full suite (uses isolated in-memory SQLite; PostgreSQL integration tests skip unless isolated Postgres env var is set; includes Phase 8I.2–8I.6 tests `test_phase8i2_content_grounding.py`, `test_phase8i3_question_generation.py`, `test_phase8i4_answer_evaluation.py`, `test_phase8i5_adaptive_mastery.py`, `test_phase8i6_syllabus_pyq.py`):
```powershell
Push-Location backend
& "..\..\AI-Study-Pal-V2\backend\venv\Scripts\pytest.exe" -q
Pop-Location
```

Targeted suites:
```powershell
Push-Location backend
& "..\..\AI-Study-Pal-V2\backend\venv\Scripts\pytest.exe" tests/test_evidence_intelligence.py tests/test_mastery_consistency.py tests/test_viva.py tests/test_revision.py tests/test_sessions.py tests/test_account_privacy.py -q
Pop-Location
```

## 4. Isolated PostgreSQL Integration Tests

Never run `initdb.exe` in parallel with pytest or Vite (causes timeouts). Run `tests/test_postgres_integration.py` **sequentially** against a dedicated temporary PostgreSQL 17 cluster using the reusable PowerShell helper (which avoids Windows `pg_ctl` handle inheritance hangs, enforces bounded timeouts, and guarantees cleanup):
```powershell
& ".\scripts\run-pg17-tests.ps1"
```
Never run `test_postgres_integration.py` against the personal `ai_study_pal_v2` database.

## 5. Frontend Checks

```powershell
Push-Location frontend
npm run lint      # ESLint (0 errors required)
npm test          # Vitest (unit tests)
npm run build     # Vite production build
Pop-Location
```

## 6. Playwright E2E Workflows

Always run Playwright via its managed `webServer` (`backend/tests/e2e_server.py` on `http://127.0.0.1:5188` with isolated SQLite + all 13 Alembic migrations). Rebuild `frontend/dist` before running E2E after any frontend change!

```powershell
$env:E2E_BROWSER_PATH = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$env:E2E_PYTHON = "C:\Users\Ansh Kumar\Desktop\AI STUDY PAL\AI-Study-Pal-V2\backend\venv\Scripts\python.exe"
Push-Location frontend
npx playwright test e2e/academic-workflows.spec.js e2e/ai-mentor.spec.js
Pop-Location
```

Projects in `frontend/playwright.config.js`: `desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light` (global `reducedMotion: "reduce"`).

> Note: When recording full-motion animation videos (`DayNightToggle`, `EyeFollow`, `DynamicIslandNav`, `NewtonCradleLoader`, `TaffyUploadButton`), create a temporary spec overriding `reducedMotion: "no-preference"`, save outputs outside Git (e.g., Windows Downloads), and remove the temporary spec before committing.

## 7. Latest Verified Results (`feature/academic-content-grounding` — Phase 8I.9 & 8I.10)

| Suite | Result |
|---|---|
| Full Backend pytest (`pytest -q`, Phase 8I.9) | `263 passed, 9 skipped in 46.10s` (`STUDY_PAL_TEST_POSTGRES_URL` unset) |
| Targeted Backend Mock Exam & OR (`pytest -q`, Phase 8I.10) | `7 passed in 4.18s` |
| Disposable PG17 (`scripts/run-pg17-tests.ps1`) | `9 passed in 6.60s` |
| Frontend ESLint / Vitest / Build (Phase 8I.10) | `0` errors / `21` files (`88 passed`, `11.52s`) / `990ms` |
| Playwright E2E (Phase 8I.9 full / Phase 8I.10 `mock-exams.spec.js`) | `80/80` across 4 projects / `4/4` (`desktop-dark`, `mobile-light`, `48.8s`) |
| Redacted Gitleaks Scan | `0` leaks found |
| Phase 8I.5 20-Profile Adaptive Benchmark | `20/20 (100.0%)` (up from `10/20` `50.0%`) |
