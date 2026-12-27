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

Full suite (uses isolated in-memory SQLite; PostgreSQL integration tests skip unless isolated Postgres env var is set; includes Phase 8I.2 `test_phase8i2_content_grounding.py` and Phase 8I.3 `test_phase8i3_question_generation.py`):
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

## 7. Latest Verified Results (`feature/profile-account-settings` — Phase 8H.4D)

| Suite | Result |
|---|---|
| Full Backend pytest (`pytest -q`) | `209 passed, 7 skipped in 142.75s` (`STUDY_PAL_TEST_POSTGRES_URL` unset) |
| Disposable PostgreSQL 17 (`initdb`/`pg_ctl`: `test_postgres_integration.py` + `test_mock_exam_postgres_concurrency.py`) | `7 passed in 9.09s` + `7a3c9e5d10f2` ↔ `8b4d1f6a20c9` rehearsal & avatar/Google concurrency |
| Frontend ESLint / Vitest / Build | `0` errors / `19` files (`78 passed`, `12.31s`) / `1.55s` |
| Complete Playwright E2E (all specs × 4 projects = 72 tests) | `72 passed (16.1m)` (`desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light`) |
