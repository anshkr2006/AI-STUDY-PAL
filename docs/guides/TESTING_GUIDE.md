# AI Study Pal — Testing & Verification Guide

## 1. Local Environment Paths (Windows)

This repository (`AI-Study-Pal-V2-glass-v4`) does **not** have a local `backend/venv`. Use the sibling virtual environment:

- **Python / pytest executable:** `backend/venv/Scripts/python.exe` on Windows (`backend/venv/bin/python` on Linux/macOS), or any activated virtual environment with `backend/requirements.txt` installed.
- **System Chrome (Playwright):** `C:\Program Files\Google\Chrome\Application\chrome.exe`

Never print, copy, or commit `.env` values (`DATABASE_URL`, `SECRET_KEY`, `GEMINI_API_KEY`).

## 2. Starting Dev Servers

Backend (`http://127.0.0.1:5000`):
```powershell
Set-Location backend
.\venv\Scripts\python.exe run.py   # Linux/macOS: ./venv/bin/python run.py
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

Maintenance CLI (cleans up expired guest demos, long-expired/revoked `auth_sessions` in bounded batches, and pending post-deletion file cleanups):
```powershell
Set-Location backend
.\venv\Scripts\flask.exe --app run.py cleanup-guests
.\venv\Scripts\flask.exe --app run.py cleanup-sessions
```
Reusable Windows scheduling helper for 30-minute guest cleanup (does not install automatically):
```powershell
& ".\scripts\cleanup-guests.ps1"           # Direct one-shot run
& ".\scripts\cleanup-guests.ps1" -Install  # Optional 30-minute Scheduled Task
& ".\scripts\cleanup-guests.ps1" -Uninstall
```

## 3. Backend Tests (Pytest)

Full suite (uses isolated in-memory SQLite; PostgreSQL integration tests skip unless isolated Postgres env var is set; includes Phase 8I.2–8I.6 tests `test_phase8i2_content_grounding.py`, `test_phase8i3_question_generation.py`, `test_phase8i4_answer_evaluation.py`, `test_phase8i5_adaptive_mastery.py`, `test_phase8i6_syllabus_pyq.py`):
```powershell
Push-Location backend
.\venv\Scripts\pytest.exe -q
Pop-Location
```

Targeted suites:
```powershell
Push-Location backend
.\venv\Scripts\pytest.exe tests/test_evidence_intelligence.py tests/test_mastery_consistency.py tests/test_viva.py tests/test_revision.py tests/test_sessions.py tests/test_account_privacy.py tests/test_email_auth_security.py tests/test_email_hardening_brevo.py -q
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
npm run lint                       # ESLint (0 errors required)
npx vitest run --maxWorkers=2      # Use --maxWorkers=2 on Windows to avoid parallel jsdom timeouts
npm run build                      # Vite production build
Pop-Location
```

### Linux Docker 512 MiB Verification (GitHub Actions)
- Workflow: [`.github/workflows/linux-docker-memory-check.yml`](../../.github/workflows/linux-docker-memory-check.yml)
- Stress harness: [`scripts/linux_docker_stress.py`](../../scripts/linux_docker_stress.py)
- Verifies `--memory=512m --memory-swap=512m --cpus=1` with PostgreSQL 17, Gunicorn (`--workers 1 --threads 4`), INT8 ONNX (`model_quint8_avx2.onnx`), and TF-IDF fallback comparison.

## 6. Playwright E2E Workflows

Always run Playwright via its managed `webServer` (`backend/tests/e2e_server.py` on `http://127.0.0.1:5188` with isolated SQLite + all 13 Alembic migrations). Rebuild `frontend/dist` before running E2E after any frontend change!

```powershell
$env:E2E_BROWSER_PATH = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$env:E2E_PYTHON = "<repo-root>\backend\venv\Scripts\python.exe"  # or python3 on Linux/macOS
Push-Location frontend
npx playwright test e2e/academic-workflows.spec.js e2e/ai-mentor.spec.js
Pop-Location
```

Projects in `frontend/playwright.config.js`: `desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light` (global `reducedMotion: "reduce"`).

> Note: When recording full-motion animation videos (`DayNightToggle`, `EyeFollow`, `DynamicIslandNav`, `NewtonCradleLoader`, `TaffyUploadButton`), create a temporary spec overriding `reducedMotion: "no-preference"`, save outputs outside Git (e.g., Windows Downloads), and remove the temporary spec before committing.

## 7. Latest Verified Results (`feature/guest-demo-experience` — Phase 8J.3)

| Suite | Result |
|---|---|
| Full Backend pytest (`pytest -q`, Phase 8J.3) | `272 passed, 10 skipped, 3 warnings in 111.88s` (`STUDY_PAL_TEST_POSTGRES_URL` unset) |
| Disposable PG17 (`scripts/run-pg17-tests.ps1`) | `10 passed in 11.97s` (includes `a4d8f2c1b9e7` reversible migration) |
| Frontend ESLint / Vitest / Build (Phase 8J.3) | `0` errors / `22` files (`90 passed`, `16.86s`) / `1.55s` |
| Full Playwright E2E (`npx playwright test`, 4 projects, 17 specs) | `89 passed, 3 skipped (12.6m)` (`3` intentional skips on non-`desktop-dark` copies of `320px–1920px` sweep) |
| Redacted Gitleaks Scan | `backend/app` & `backend/migrations`: `0` leaks found |
