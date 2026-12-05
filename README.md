# University Classroom Allocation System

A web application that helps a university administrator assign classrooms to lectures.
The system recommends suitable classrooms and detects conflicts. The administrator always makes the final decision.

Full requirements and confirmed decisions: [SRS.md](SRS.md).

## What it does

- **Faculties, classrooms, teachers, lectures:** create, edit, activate/deactivate, soft delete.
- **Recommendations:** for a lecture, lists free classrooms that are big enough, own-faculty rooms first, then shared rooms, smallest sufficient first. If nothing fits, the largest rooms are shown with their seat shortfall. Busy rooms appear in a separate "with conflict" list.
- **Rules:**
  - Teacher clashes are blocked when a lecture is saved and cannot be overridden.
  - Another faculty's dedicated room can never be used.
  - Capacity shortfalls and classroom double-bookings need an explicit acknowledgement and are recorded in the history.
- **Timetables:** visual weekly grid by faculty, classroom (with free slots) or teacher.
- **Free classrooms:** which classrooms are empty on a day and time (filter by faculty and seats), and when a chosen classroom is empty during the week.
- **Dashboard, 7 reports, allocation history.**
- **End of semester:** one action frees every classroom; keep the lectures for reuse or delete them all. History is kept.

Teaching week: Monday–Friday, 08:30–17:35. Times can be entered to the minute.

## Stack

| Part | Technology |
|------|------------|
| Backend | Python 3.13+, FastAPI, SQLAlchemy 2, Alembic |
| Database | PostgreSQL 17 |
| Frontend | React 19 + TypeScript (Vite), TanStack Query |
| Deployment | Docker Compose (nginx serves the frontend and proxies `/api`) |

## Deploy for free (Render + Neon)

Step-by-step guide: [DEPLOY.md](DEPLOY.md). The production database starts empty apart from the administrator account.

## Run the full system with Docker

```bash
cp .env.example .env
# Edit .env: set POSTGRES_PASSWORD and a random SECRET_KEY (at least 32 characters)
docker compose --profile full up -d --build
```

Then create the administrator account (the password is asked interactively):

```bash
docker compose exec backend python -m app.create_admin admin
```

Open http://localhost:8080 (or the `WEB_PORT` you set).

Optional, for a demo only (never on the real database):

```bash
docker compose exec backend python -m app.seed_demo
```

### Backups

All data lives in the `pgdata` Docker volume. Back it up regularly, for example:

```bash
docker compose exec db pg_dump -U ucas ucas > backup-$(date +%F).sql
```

For a hosted database (Neon), use `scriptsackup.ps1` and `scripts
estore.ps1` (see [DEPLOY.md](DEPLOY.md)).

## Development

```bash
docker compose up -d db                     # PostgreSQL only, on localhost:5433

cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt     # Windows; use .venv/bin/python on Linux/macOS
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m app.create_admin admin
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

cd ../frontend
npm install
npm run dev                                  # http://localhost:5173, proxies /api to port 8000
```

If port 8000 is taken, run the API on another port and start Vite with `VITE_API_TARGET=http://localhost:<port>`.

API documentation: http://localhost:8000/docs

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest        # 109 tests; uses a separate ucas_test database
cd frontend && npm run build                        # type-check + production build
```

Browser smoke test (login, allocate, timetables, reports, history). It makes one real allocation in the target database:

```bash
pip install playwright
UCAS_E2E_URL=http://localhost:8080 UCAS_E2E_PASSWORD=... python e2e/smoke_test.py
```

## Project layout

```
backend/app/
  models.py            database tables
  services/rules.py    pure scheduling rules (overlap, faculty, capacity, ranking)
  services/scheduling.py, allocation.py, stats.py
  routers/             API endpoints
backend/app/frontend.py  serves the built website from the API (single-service hosting)
backend/alembic/       migrations
Dockerfile, render.yaml  single-service image and Render blueprint
scripts/               backup and restore (PowerShell, via Docker)
frontend/src/pages/    one file per screen
e2e/                   browser smoke test
```
