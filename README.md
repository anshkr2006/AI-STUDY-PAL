# AI Study Pal V2

An adaptive academic intelligence platform for university students.

## Planned Features (Future Phases)

1. Syllabus vs Notes Gap Analyzer
2. Previous Year Question Paper Analysis
3. Adaptive Weakness Detection
4. Personalized Study Planner
5. AI Viva Simulator
6. Performance Analytics

## Tech Stack

- **Frontend:** React, Vite, Tailwind CSS
- **Backend:** Python Flask (REST APIs, Application Factory + Blueprints)
- **Database (Phase 2+):** PostgreSQL, SQLAlchemy, Flask-Migrate
- **Testing:** Pytest
- **Version Control:** Git

## Project Structure

```text
AI-Study-Pal-V2/
├── backend/
│   ├── app/
│   │   ├── __init__.py       # Flask application factory (create_app)
│   │   ├── config.py         # Environment-based configuration
│   │   ├── extensions.py     # SQLAlchemy and Flask-Migrate instances
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── subject.py    # Subject model (one-to-many with User)
│   │   │   └── user.py       # User model with email normalization & Werkzeug hashing
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py       # Auth endpoints (/register, /login, /logout, /me, /csrf-token)
│   │   │   ├── health.py     # GET /api/health and GET /api/health/db endpoints
│   │   │   └── subjects.py   # Protected CRUD endpoints for /api/subjects
│   ├── migrations/           # Alembic / Flask-Migrate database migrations
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_auth.py      # Isolated login, logout, session, CSRF, rate-limit tests
│   │   ├── test_auth_register.py # Isolated registration API tests
│   │   ├── test_health.py    # Pytest health check tests
│   │   ├── test_security_config.py # SECRET_KEY and credentialed CORS tests
│   │   ├── test_subjects.py  # Subject CRUD, validation, CSRF, and isolation tests
│   │   └── test_user_model.py # Isolated User model tests
│   ├── .env.example          # Example backend environment variables
│   ├── requirements.txt      # Python dependencies
│   └── run.py                # Flask development server entrypoint
├── frontend/
│   ├── src/
│   │   ├── App.jsx           # Root component with backend health status
│   │   ├── index.css         # Tailwind CSS entry
│   │   └── main.jsx          # React entrypoint
│   ├── .env.example          # Example frontend environment variables
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── .gitignore
└── README.md
```

## Setup & Run (Windows PowerShell)

### 1. Backend Setup

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Configure DATABASE_URL in .env, then apply migrations:
flask --app run:app db upgrade
python run.py
```

The backend runs at `http://127.0.0.1:5000` (health checks: `GET http://127.0.0.1:5000/api/health` and `GET http://127.0.0.1:5000/api/health/db`).

### 2. Frontend Setup

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

The frontend runs at `http://localhost:5173`.

### 3. Run Backend Tests

```powershell
cd backend
.\venv\Scripts\Activate.ps1
pytest
```

## API Endpoints

- `GET /api/health` — Service health status
- `GET /api/health/db` — PostgreSQL connectivity check (`200` connected, `503` disconnected)
- `POST /api/auth/register` — Register a new user account:
  - **Request JSON:** `{"name": "Ansh Kumar", "email": "ansh@example.com", "password": "SecurePassword123"}` (minimum 8 characters)
  - **Responses:**
    - `201 Created`: User created (returns `id`, `name`, `email`, `created_at`; never returns passwords or hashes)
    - `400 Bad Request`: Invalid JSON or validation error
    - `409 Conflict`: Email already registered
- `GET /api/auth/csrf-token` — Issue a CSRF token (`X-CSRFToken` header for state-changing requests)
- `POST /api/auth/login` — Authenticate user and create an `HttpOnly`, `SameSite=Lax` session cookie (rate limited to `5 per minute`):
  - **Request JSON:** `{"email": "ansh@example.com", "password": "SecurePassword123"}`
  - **Responses:** `200 OK` (user object), `400 Bad Request`, `401 Unauthorized`, `429 Too Many Requests`
- `POST /api/auth/logout` — Clear authenticated session (`200 OK`, `401 Unauthorized` if not logged in)
- `GET /api/auth/me` — Return currently authenticated user (`200 OK`, `401 Unauthorized` if not logged in)

### Subjects (`/api/subjects`, requires authenticated session + `X-CSRFToken` on mutations)

- `GET /api/subjects` — List the authenticated user's subjects (supports `?search=` and `?semester=` query parameters; returns `subjects`, `total`, `semesters`)
- `POST /api/subjects` — Create a subject (`name` required; `subject_code`, `semester`, `description` optional; `201 Created` or `400 Bad Request`)
- `GET /api/subjects/<id>` — Fetch a single owned subject (`200 OK` or `404 Not Found`)
- `PATCH /api/subjects/<id>` — Update an owned subject (`200 OK`, `400 Bad Request`, or `404 Not Found`)
- `DELETE /api/subjects/<id>` — Delete an owned subject (`200 OK` or `404 Not Found`)

## Database Schema

- **`users`**: `id` (PK), `name`, `email` (unique, indexed), `password_hash`, `created_at`, `updated_at`
- **`subjects`**: `id` (PK), `user_id` (FK -> `users.id` `ON DELETE CASCADE`, indexed), `name` (required), `subject_code` (nullable), `semester` (nullable), `description` (nullable), `created_at`, `updated_at`

## My Subjects Module Overview

Authenticated students can manage their courses in **My Subjects** (`/dashboard/subjects`):
1. **Data Isolation**: Every query filters by `current_user.id`; accessing or mutating another user's subject returns `404`.
2. **Frontend Integration**: `frontend/src/api/subjects.js` wraps `/api/subjects` with `credentials: "include"` and automatic `X-CSRFToken` headers.
3. **Dashboard Overview**: `/dashboard` fetches live subject counts and recently added subjects from PostgreSQL and links directly to `/dashboard/subjects/:id`.
