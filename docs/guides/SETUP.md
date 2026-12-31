# AI Study Pal — Windows Setup & Run Guide

## 1. Prerequisites (Windows)

- **Python**: 3.12+ (tested with Python 3.14 in `backend/venv`)
- **Node.js & npm**: Node 20+ / npm 10+
- **PostgreSQL**: PostgreSQL 17 running on `localhost:5432`
- **Optional**:
  - Tesseract OCR (for scanned image-only PDFs; text-based PDFs work via PyMuPDF without Tesseract)
  - `GEMINI_API_KEY` (only if explicitly enabling external AI in Settings; local mode requires no API key)

## 2. Environment Configuration

Copy the example environment files if `.env` does not already exist (never commit `.env` files):

```powershell
# Backend environment
Copy-Item backend\.env.example backend\.env

# Frontend environment (optional if using Vite proxy / defaults)
Copy-Item frontend\.env.example frontend\.env
```

Edit `backend\.env` locally to set:
- `SECRET_KEY`: strong random secret key (`python -c "import secrets; print(secrets.token_hex(32))"`)
- `DATABASE_URL`: `postgresql+psycopg://<db_user>:<db_password>@localhost:5432/ai_study_pal_v2`
- `CORS_ORIGINS`: `http://localhost:5173`
- `AI_PROVIDER`: `local` (default)
- `MAIL_TRANSPORT`: `smtp` (default local Mailpit on `127.0.0.1:1025`; optional `brevo` in production with `BREVO_API_KEY=<your-brevo-api-key>`, `EMAIL_DAILY_TOTAL_LIMIT=280`, `EMAIL_DAILY_SIGNUP_LIMIT=230`)

## 3. Backend Setup & Database Migrations

```powershell
Push-Location backend

# Create & activate virtual environment (if not already present)
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install Python dependencies
pip install -r requirements.txt

# Apply PostgreSQL migrations
$env:FLASK_APP = "run.py"
.\venv\Scripts\flask.exe db upgrade

Pop-Location
```

## 4. Frontend Setup

```powershell
Push-Location frontend
npm install
Pop-Location
```

## 5. Running the Application Locally

Start the Flask backend (`http://127.0.0.1:5000`) and Vite frontend (`http://localhost:5173`) in separate terminals:

```powershell
# Terminal 1 — Backend
Push-Location backend
.\venv\Scripts\python.exe run.py
```

```powershell
# Terminal 2 — Frontend
Push-Location frontend
npm run dev
```

## 6. Testing & Verification Commands

### Backend Unit & Integration Tests (49 tests, isolated SQLite in-memory DB)
```powershell
Push-Location backend
.\venv\Scripts\pytest.exe -v
Pop-Location
```

### Frontend Production Build
```powershell
Push-Location frontend
npm run build
Pop-Location
```

### Health Checks (with Backend running)
```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/health
Invoke-RestMethod http://127.0.0.1:5000/api/health/db
```

### Docker Compose (if Docker Desktop is installed)
```powershell
docker compose up --build
```

### ONNX MiniLM Embeddings (FP32 Local vs. INT8 512 MiB Containers)
- **Clean-clone Docker build (`backend/Dockerfile`):** Automatically downloads `onnx/model_quint8_avx2.onnx` (`21.98 MB`), `tokenizer.json`, and `config.json` from `sentence-transformers/all-MiniLM-L6-v2` (pinned HF commit `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` with SHA-256 verification) into `/app/instance/models/all-MiniLM-L6-v2`.
- **Runtime configuration (`backend/.env`):**
  - `ENABLE_LOCAL_EMBEDDINGS=true` (or `false` for TF-IDF fallback).
  - `ONNX_MODEL_FILENAME=model_quint8_avx2.onnx` (defaults to `model.onnx` if present locally, and automatically falls back to `model_quint8_avx2.onnx` when `model.onnx` is absent).
  - `ONNX_GRAPH_OPT_LEVEL=basic` (`ORT_ENABLE_BASIC`), `ONNX_EMBEDDING_BATCH_SIZE=8`, `ONNX_CACHE_MAX_SIZE=256`.
  - Gunicorn production defaults (`backend/Dockerfile`): `--workers 1 --threads 4 --max-requests 500 --max-requests-jitter 50`, `MALLOC_ARENA_MAX=2`, `TOKENIZERS_PARALLELISM=false`.
- **Rollback:** To revert to FP32 `model.onnx` (`86.22 MB`), keep `model.onnx` in `backend/instance/models/all-MiniLM-L6-v2/onnx/` (or set `ONNX_MODEL_FILENAME=model.onnx` and `ONNX_GRAPH_OPT_LEVEL=all`); to disable ONNX entirely, set `ENABLE_LOCAL_EMBEDDINGS=false`.
