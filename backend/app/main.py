from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.frontend import add_security_headers, mount_frontend
from app.routers import (
    allocations,
    availability,
    auth,
    classrooms,
    faculties,
    history,
    lectures,
    reports,
    semester,
    teachers,
    timetables,
)

settings = get_settings()

app = FastAPI(title="University Classroom Allocation System", version="1.0.0")

add_security_headers(app, https=settings.app_env == "production")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(faculties.router)
app.include_router(classrooms.router)
app.include_router(teachers.router)
app.include_router(lectures.router)
app.include_router(allocations.router)
app.include_router(availability.router)
app.include_router(history.router)
app.include_router(timetables.router)
app.include_router(reports.router)
app.include_router(semester.router)


@app.get("/api/live", tags=["health"])
def live() -> dict[str, str]:
    """Liveness check without touching the database (lets a hosted database sleep)."""
    return {"status": "ok"}


@app.get("/api/health", tags=["health"])
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}


# Must come last: its catch-all route answers every GET that no API route matched.
mount_frontend(app, settings.static_dir)
