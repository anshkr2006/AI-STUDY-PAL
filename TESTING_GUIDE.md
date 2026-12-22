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

Health checks:
- Backend: `GET http://127.0.0.1:5000/api/health` → `200 OK`
- Frontend: `GET http://localhost:5173/` → `200 OK`

## 3. Backend Tests (Pytest)

Full suite (uses isolated in-memory SQLite; PostgreSQL integration tests skip unless isolated Postgres env var is set):
```powershell
Push-Location backend
& "..\..\AI-Study-Pal-V2\backend\venv\Scripts\pytest.exe" -q
Pop-Location
```

Targeted suites:
```powershell
Push-Location backend
& "..\..\AI-Study-Pal-V2\backend\venv\Scripts\pytest.exe" tests/test_evidence_intelligence.py tests/test_mastery_consistency.py tests/test_viva.py tests/test_revision.py -q
Pop-Location
```

## 4. Isolated PostgreSQL Integration Tests

Never run `initdb.exe` in parallel with pytest or Vite (causes timeouts). Run `tests/test_postgres_integration.py` **sequentially** against a dedicated temporary PostgreSQL 17 cluster — never against the personal `ai_study_pal_v2` database.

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

## 7. Latest Verified Results (`feature/mock-exam-simulator` — Phase 8E.3)

| Suite | Result |
|---|---|
| Backend pytest | `151 passed, 6 skipped (22.54s)` (incl. 9-subject `test_academic_evaluator.py` `2/2`) |
| Isolated PostgreSQL 17.12 (`psycopg` v3) | `6 passed in 5.85s` (incl. `test_mock_exam_postgres_concurrency.py` + `5e8f3c1b29d4` reversibility OK) |
| Frontend ESLint | `0` errors |
| Frontend Vitest | `11/11` files, `35/35` tests passed (`4.90s`) |
| Frontend production build | Passed in `835ms` |
| Playwright `mock-exams.spec.js` (all 4 projects: `desktop/mobile × dark/light`) | `4 passed (51.7s)` (full 7-spec 32-test suite passed in `6.7m` in Phase 8E.2) |
| Responsive overflow audit (`320–1920px` × light/dark) | `16/16 OK` (`overflowIssues: []`) (Phase 8E.2) |
