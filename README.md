# University Classroom Allocation System

A web application that helps a university administrator assign classrooms to lectures.
The system recommends suitable classrooms and detects conflicts; the administrator always makes the final decision.

Full requirements: [SRS.md](SRS.md).

## Stack

- Backend: Python, FastAPI, SQLAlchemy, Alembic
- Database: PostgreSQL
- Frontend: React + TypeScript (Vite)
- Packaging: Docker Compose

## Quick start (development)

```bash
cp .env.example .env          # then edit the values
docker compose up -d db       # PostgreSQL on port 5433
```

Backend and frontend instructions are added as those parts are built.
