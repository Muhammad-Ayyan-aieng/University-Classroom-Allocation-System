"""Shared helpers: 404 lookups, structured errors, and the D3 'blocked while allocated' queries."""

from typing import Any, TypeVar

from fastapi import HTTPException, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.models import Allocation, Classroom, Lecture

T = TypeVar("T")


def api_error(status_code: int, code: str, message: str, **extra: Any) -> HTTPException:
    """Errors carry a stable machine-readable code plus a human message."""
    return HTTPException(status_code=status_code, detail={"code": code, "message": message, **extra})


def get_live(db: Session, model: type[T], obj_id: int, label: str) -> T:
    obj = db.get(model, obj_id)
    if obj is None or getattr(obj, "deleted_at", None) is not None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", f"{label} {obj_id} not found")
    return obj


def active_allocations_query() -> Select[tuple[Allocation]]:
    return (
        select(Allocation)
        .join(Lecture, Allocation.lecture_id == Lecture.id)
        .where(Allocation.status == "active", Lecture.deleted_at.is_(None))
    )


def affected_summary(allocs: list[Allocation]) -> list[dict[str, Any]]:
    return [
        {
            "lecture_id": a.lecture.id,
            "subject_name": a.lecture.subject_name,
            "day": a.lecture.day,
            "start_time": a.lecture.start_time.strftime("%H:%M"),
            "end_time": a.lecture.end_time.strftime("%H:%M"),
            "classroom": a.classroom.name,
            "student_count": a.lecture.student_count,
        }
        for a in allocs
    ]


def raise_if_allocated(allocs: list[Allocation], message: str) -> None:
    """D3: refuse the change and list affected lectures so the admin can reassign them first."""
    if allocs:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "has_active_allocations",
            message,
            affected=affected_summary(allocs),
        )


def allocations_for_faculty(db: Session, faculty_id: int) -> list[Allocation]:
    q = active_allocations_query().join(Classroom, Allocation.classroom_id == Classroom.id).where(
        (Lecture.faculty_id == faculty_id) | (Classroom.faculty_id == faculty_id)
    )
    return list(db.scalars(q).unique())


def allocations_for_classroom(db: Session, classroom_id: int) -> list[Allocation]:
    return list(db.scalars(active_allocations_query().where(Allocation.classroom_id == classroom_id)).unique())


def allocations_for_teacher(db: Session, teacher_id: int) -> list[Allocation]:
    return list(db.scalars(active_allocations_query().where(Lecture.teacher_id == teacher_id)).unique())
