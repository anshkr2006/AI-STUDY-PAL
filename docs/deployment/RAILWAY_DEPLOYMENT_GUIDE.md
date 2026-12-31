# AI Study Pal — Simplified Railway Deployment Guide (₹0 Portfolio & Beta)

This guide explains how to deploy **AI Study Pal** as a **single-domain** web application on **Railway** with a **strict ₹0 budget**, using **Neon** (PostgreSQL) and **Brevo** (HTTPS email). No Backblaze account, no separate frontend host, and no credit card are required.

---

## 1. Railway Free & Trial Plan Limits (Verified)

| Resource | Trial Plan (First 30 Days) | Free Plan (Ongoing, $0/mo) |
| --- | --- | --- |
| **Credit Card Required** | No | No |
| **Usage Credit** | $5 one-time | $5/month (resets monthly, does not roll over) |
| **RAM / CPU per Service** | Up to 1 GB RAM / 2 vCPU | **0.5 GB (512 MB) RAM** / 1 vCPU |
| **Projects / Services** | Up to 5 projects, 5 services/project | 1 project, up to 3 services |
| **Idle Behavior** | Active while trial credits last | Sleeps after ~5–10 min idle; wakes on request |
| **Persistent Volume** | Up to 3 volumes × 0.5 GB | **1 volume max, 0.5 GB (500 MB) max** |
| **Railway Bucket (S3)** | Up to 50 GB-month | **1 bucket, up to 10 GB-month** (API ops & egress free; $0.015/GB-month if over; files preserved if credits pause) |

> **Why single-domain + INT8 ONNX matters:** On the ongoing Free Plan (512 MB RAM), running **one** container (Flask + Gunicorn serving the static React build) with the **INT8 quantized ONNX model** (`model_quint8_avx2.onnx`) fits within the 512 MB ceiling and avoids splitting your $5/month credit across two services.

---

## 2. Storage Comparison: Railway Volume vs. Railway Native Bucket

| Criteria | Option A: `STORAGE_BACKEND=local` + Railway Volume | Option B: `STORAGE_BACKEND=s3` + Railway Native Bucket **(Recommended)** |
| --- | --- | --- |
| **Free Capacity** | **0.5 GB (500 MB)** | **10 GB** (20× larger) |
| **Deploys & Restarts** | Volume attaches to a single container instance; overlapping/rolling deploys can lock or briefly interrupt traffic | **Zero-downtime** stateless deploys; files live outside the container |
| **Setup Effort** | Mount volume at `/app/instance` | Create Bucket in Railway → copy 5 S3 variables |
| **Code Readiness** | Built-in default (`local`) | Already built & tested in Phase 8O.6 (`storage_service.py` + `PendingStorageDeletion`) |

**Recommendation:** Use **Option B (`STORAGE_BACKEND=s3` with Railway Native Bucket)** for reliable portfolio & beta persistence. If you ever want zero extra clicks, Option A (`STORAGE_BACKEND=local` + 0.5 GB Volume) also works with no code changes.

---

## 3. Single-Domain Architecture (Why Auth Just Works)

The root [`Dockerfile`](../../Dockerfile) builds the React (`frontend/dist`) bundle in Stage 1 (Node 22) and copies it into the Flask + Gunicorn image in Stage 2 (`/app/frontend_dist`).
- `VITE_API_BASE_URL=""` causes every frontend API call to hit `/api/*` on the **exact same origin**.
- Flask serves `/api/*` directly and serves `frontend_dist` (`index.html` + `/assets/*`) for all non-API `GET`/`HEAD` routes.
- `ProxyFix` (`TRUST_PROXY_HEADERS=true`) reads Railway's `X-Forwarded-Proto` and `X-Forwarded-For` headers so HTTPS cookies and per-user rate limits work accurately.
- **Result:** `SESSION_COOKIE_SAMESITE=Lax` + `SESSION_COOKIE_SECURE=true` work across Chrome, Safari/iOS, and Firefox with **zero cross-origin cookie issues**, and Google OAuth needs only **one** Authorized JavaScript Origin.

---

## 4. Step-by-Step Deployment Setup (₹0)

### Step 1 — Create Neon PostgreSQL Database (Free Tier)
1. Sign up at [neon.tech](https://neon.tech) (no credit card required).
2. Create a project (e.g., `ai-study-pal`) in a region close to your Railway region (e.g., US East or Singapore/EU).
3. Copy the **Connection String** (e.g., `postgresql://neondb_owner:...@ep-....neon.tech/neondb?sslmode=require`).
4. Note: `Config` automatically converts `postgresql://` to `postgresql+psycopg://` and enables `pool_pre_ping=True` + `pool_recycle=300` for Neon serverless stability.

### Step 2 — Create Railway Project & Native Bucket
1. Sign up / log in at [railway.com](https://railway.com) with GitHub.
2. Click **New Project → Deploy from GitHub Repo** and select your `AI-STUDY-PAL` repository (wait to trigger deploy or configure variables first).
3. Railway automatically detects [`railway.toml`](../../railway.toml) and builds [`Dockerfile`](../../Dockerfile), running `flask --app run.py db upgrade` before starting Gunicorn and checking `/api/health`.
4. In the same Railway project, click **+ New → Bucket** (Railway Object Storage).
5. Open the Bucket's **Credentials** tab and note:
   - `Endpoint` (e.g., `https://storage.railway.app`)
   - `Bucket Name`
   - `Region` (usually `auto`)
   - `Access Key ID`
   - `Secret Access Key`

### Step 3 — Generate Strong Secrets Locally
Run these two commands in PowerShell/terminal (each outputs a 43-character random string; **never reuse the same string for both**):
```powershell
python -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(32))"
python -c "import secrets; print('AUTH_OTP_HMAC_SECRET=' + secrets.token_urlsafe(32))"
```

### Step 4 — Configure Railway Service Variables
Open your web service → **Variables** tab and paste the variables from [`docs/deployment/railway.env.example`](./railway.env.example):
1. Set `FLASK_ENV=production`, `FLASK_DEBUG=false`, `TRUST_PROXY_HEADERS=true`.
2. Paste your generated `SECRET_KEY` and `AUTH_OTP_HMAC_SECRET`.
3. Paste your Neon `DATABASE_URL`.
4. Set `STORAGE_BACKEND=s3` and paste the 5 Railway Bucket credentials (`S3_ENDPOINT_URL`, `S3_BUCKET_NAME`, `S3_REGION`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`), plus `S3_ADDRESSING_STYLE=virtual` and `S3_DELETE_ALL_VERSIONS=false`.
5. Set Brevo email vars: `MAIL_ENABLED=true`, `MAIL_TRANSPORT=brevo`, `BREVO_API_KEY=...`, `MAIL_DEFAULT_SENDER=AI Study Pal <your-verified-sender@gmail.com>`.
6. Set Google OAuth vars (both backend & Vite build args):
   - `GOOGLE_AUTH_ENABLED=true`
   - `GOOGLE_CLIENT_ID=<your-id>.apps.googleusercontent.com`
   - `VITE_GOOGLE_AUTH_ENABLED=true`
   - `VITE_GOOGLE_CLIENT_ID=<your-id>.apps.googleusercontent.com`
   - `VITE_API_BASE_URL=` (empty string)
7. Set `ENABLE_LOCAL_EMBEDDINGS=true` (uses the INT8 ONNX model bundled during Docker build). Leave `GEMINI_API_KEY=` empty unless you explicitly want free-tier Gemini enabled.

### Step 5 — Generate Domain & Update Origin Variables
1. In your Railway web service → **Settings → Networking → Generate Domain** (you get `https://<your-app>.up.railway.app`).
2. Update these two Railway **Variables** to match that exact `https://` URL:
   - `PUBLIC_APP_URL=https://<your-app>.up.railway.app`
   - `CORS_ORIGINS=https://<your-app>.up.railway.app`
3. In **Google Cloud Console → APIs & Services → Credentials → OAuth 2.0 Client ID**:
   - Add `https://<your-app>.up.railway.app` under **Authorized JavaScript origins** (keep `http://localhost:5173` if you still test locally).
4. Trigger a **Redeploy** in Railway so Vite picks up `VITE_GOOGLE_*` and `PUBLIC_APP_URL` is active.

### Step 6 — Smoke Test Checklist
1. Visit `https://<your-app>.up.railway.app/api/health` → `{"status": "ok", ...}`
2. Visit `https://<your-app>.up.railway.app/api/health/db` → `{"database": "connected", "status": "ok"}`
3. Open `https://<your-app>.up.railway.app` → test **Guest Demo**, **Email OTP Signup** (via Brevo), **Google Sign-In**, **PDF Upload & Preview** (stored in Railway Bucket), and **Page Refresh** on `/dashboard/settings`.
