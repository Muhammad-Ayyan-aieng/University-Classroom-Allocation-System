"""Database-backed scheduling checks shared by lectures and allocations."""

from dataclasses import dataclass
from datetime import UTC, datetime, time
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import api_error
from app.models import Administrator, Allocation, AllocationHistory, Classroom, Lecture
from app.services.rules import capacity_shortfall, overlaps


@dataclass(frozen=True)
class Slot:
    """The parts of a lecture that matter for checks (may be a not-yet-saved edit)."""

    lecture_id: int | None
    faculty_id: int
    student_count: int
    day: str
    start_time: time
    end_time: time


def slot_of(lec: Lecture) -> Slot:
    return Slot(lec.id, lec.faculty_id, lec.student_count, lec.day, lec.start_time, lec.end_time)


def fmt(t: time) -> str:
    return t.strftime("%H:%M")


def lock_lecture(db: Session, lecture_id: int) -> Lecture:
    lec = db.scalar(
        select(Lecture).where(Lecture.id == lecture_id, Lecture.deleted_at.is_(None)).with_for_update(of=Lecture)
    )
    if lec is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", f"Lecture {lecture_id} not found")
    return lec


def lock_classroom(db: Session, classroom_id: int) -> Classroom:
    """Locking the room serialises allocations to it, so two requests cannot double-book silently."""
    c = db.scalar(
        select(Classroom)
        .where(Classroom.id == classroom_id, Classroom.deleted_at.is_(None))
        .with_for_update(of=Classroom)
    )
    if c is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", f"Classroom {classroom_id} not found")
    return c


def active_allocation(db: Session, lecture_id: int) -> Allocation | None:
    return db.scalar(
        select(Allocation).where(Allocation.lecture_id == lecture_id, Allocation.status == "active")
    )


def active_allocations_for(db: Session, lecture_ids: list[int]) -> dict[int, Allocation]:
    if not lecture_ids:
        return {}
    rows = db.scalars(
        select(Allocation).where(Allocation.lecture_id.in_(lecture_ids), Allocation.status == "active")
    ).unique()
    return {a.lecture_id: a for a in rows}


def teacher_clashes(
    db: Session, teacher_id: int, day: str, start: time, end: time, exclude_lecture_id: int | None
) -> list[Lecture]:
    """SRS 5.1 / D1: all of the teacher's live lectures on that day that overlap (assigned or not)."""
    q = select(Lecture).where(
        Lecture.teacher_id == teacher_id,
        Lecture.day == day,
        Lecture.deleted_at.is_(None),
        Lecture.start_time < end,
        Lecture.end_time > start,
    )
    if exclude_lecture_id is not None:
        q = q.where(Lecture.id != exclude_lecture_id)
    return list(db.scalars(q).unique())


def raise_teacher_clash(clashes: list[Lecture]) -> None:
    if clashes:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "teacher_conflict",
            "The teacher already has a lecture at an overlapping time on this day. "
            "Teacher conflicts cannot be overridden.",
            conflicts=[
                {
                    "lecture_id": c.id,
                    "subject_name": c.subject_name,
                    "day": c.day,
                    "start_time": fmt(c.start_time),
                    "end_time": fmt(c.end_time),
                }
                for c in clashes
            ],
        )


def room_conflicts(db: Session, classroom_id: int, slot: Slot) -> list[Allocation]:
    """SRS 5.2: active allocations in this room that overlap the slot on the same day."""
    q = (
        select(Allocation)
        .join(Lecture, Allocation.lecture_id == Lecture.id)
        .where(
            Allocation.classroom_id == classroom_id,
            Allocation.status == "active",
            Lecture.deleted_at.is_(None),
            Lecture.day == slot.day,
            Lecture.start_time < slot.end_time,
            Lecture.end_time > slot.start_time,
        )
    )
    if slot.lecture_id is not None:
        q = q.where(Allocation.lecture_id != slot.lecture_id)
    return list(db.scalars(q).unique())


def conflict_details(allocs: list[Allocation], slot: Slot) -> list[dict[str, Any]]:
    out = []
    for a in allocs:
        lec = a.lecture
        if not overlaps(lec.start_time, lec.end_time, slot.start_time, slot.end_time):
            continue
        out.append(
            {
                "lecture_id": lec.id,
                "subject_name": lec.subject_name,
                "teacher": lec.teacher.name,
                "faculty": lec.faculty.name,
                "day": lec.day,
                "start_time": fmt(lec.start_time),
                "end_time": fmt(lec.end_time),
                "overlap": f"{fmt(max(lec.start_time, slot.start_time))}–{fmt(min(lec.end_time, slot.end_time))}",
            }
        )
    return out


def room_warnings(db: Session, slot: Slot, room: Classroom) -> list[dict[str, Any]]:
    """Overridable warnings for putting `slot` in `room`: capacity (3.2) and classroom conflict (5.2)."""
    warnings: list[dict[str, Any]] = []
    short = capacity_shortfall(room.capacity, slot.student_count)
    if short:
        warnings.append(
            {
                "type": "capacity",
                "capacity": room.capacity,
                "student_count": slot.student_count,
                "shortfall": short,
                "message": f"{room.name} seats {room.capacity}, but the lecture has {slot.student_count} "
                f"students ({short} more than capacity).",
            }
        )
    conflicts = room_conflicts(db, room.id, slot)
    if conflicts:
        warnings.append(
            {
                "type": "classroom_conflict",
                "conflicts": conflict_details(conflicts, slot),
                "message": f"{room.name} is already allocated to another lecture at an overlapping time.",
            }
        )
    return warnings


def log_history(
    db: Session,
    admin: Administrator,
    lecture_id: int,
    action: str,
    previous_classroom_id: int | None,
    new_classroom_id: int | None,
    conflict_override: bool = False,
    capacity_acknowledged: bool = False,
    note: str | None = None,
) -> None:
    db.add(
        AllocationHistory(
            lecture_id=lecture_id,
            previous_classroom_id=previous_classroom_id,
            new_classroom_id=new_classroom_id,
            action_type=action,
            conflict_override=conflict_override,
            capacity_acknowledged=capacity_acknowledged,
            note=note,
            administrator_id=admin.id,
        )
    )


def cancel(db: Session, admin: Administrator, alloc: Allocation, note: str | None = None) -> None:
    alloc.status = "cancelled"
    alloc.cancelled_at = datetime.now(UTC)
    db.flush()  # free the one-active-allocation slot before any new one is inserted
    log_history(db, admin, alloc.lecture_id, "CANCEL", alloc.classroom_id, None, note=note)
