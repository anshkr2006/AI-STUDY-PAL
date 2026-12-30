# Contributing to AI Study Pal

Thank you for your interest in contributing to **AI Study Pal**!

## Development Setup

1. Read [AGENTS.md](./AGENTS.md) and [docs/guides/SETUP.md](./docs/guides/SETUP.md).
2. Copy `backend/.env.example` to `backend/.env` and `frontend/.env.example` to `frontend/.env.development.local`.
3. Use a local PostgreSQL 17 instance (or `docker-compose up -d`) and never commit `.env` files, database dumps, or personal PDFs.
4. For local email verification and password reset testing without external mail servers, use Mailpit (`./scripts/start-mailpit.ps1` on Windows or `mailpit` on Linux/macOS).

## Coding & UI Standards

- **Backend (`backend/app/`):** Flask blueprints under `/api/*`, SQLAlchemy models with strict `user_id` ownership checks, `@login_required` + `X-CSRFToken` on state-changing routes, and non-destructive Alembic migrations.
- **Frontend (`frontend/src/`):** React 19 + Vite + Tailwind CSS v4 + Framer Motion (`LazyMotion` with `domMax`; use `m.*`). Respect `prefers-reduced-motion` and preserve the Blueprint V2 dark/light design system.
- **Offline-First:** Core NLP and academic analytics must continue working without `GEMINI_API_KEY`.

## Verification Checklist Before Opening a PR

Run all checks locally before submitting:

```bash
# Backend
cd backend
pytest -q

# Frontend
cd frontend
npm run lint
npm test
npm run build
```

For UI or workflow changes, also run Playwright E2E tests (`npx playwright test`) using isolated synthetic test data.
