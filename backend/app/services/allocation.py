"""Recommendation engine (SRS 4.1, D5–D7) and manual allocation (SRS 4.2, 5.x).

The system never confirms an allocation on its own: `allocate` is only called by an explicit
administrator request, and overridable warnings need explicit acknowledgement flags.
"""

from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from fastapi import status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common import api_error
from app.models import Administrator, Allocation, Classroom, Lecture
from app.services import scheduling as S
from app.services.rules import capacity_shortfall, faculty_allowed, rank_key


def _room_entry(room: Classroom, lec: Lecture, conflicts: list[dict], current_id: int | None) -> dict[str, Any]:
    return {
        "classroom": {
            "id": room.id,
            "name": room.name,
            "capacity": room.capacity,
            "is_shared": room.is_shared,
            "faculty": {"id": room.faculty.id, "name": room.faculty.name} if room.faculty else None,
        },
        "is_own_faculty": room.faculty_id == lec.faculty_id,
        "shortfall": capacity_shortfall(room.capacity, lec.student_count),
        "spare_seats": max(0, room.capacity - lec.student_count),
        "conflicts": conflicts,
        "is_current": room.id == current_id,
    }


def recommend(db: Session, lec: Lecture) -> dict[str, Any]:
    """Two queries regardless of size: candidate rooms, then overlapping allocations on that day."""
    rooms = list(
        db.scalars(
            select(Classroom).where(
                Classroom.deleted_at.is_(None),
                Classroom.is_active.is_(True),
                or_(Classroom.faculty_id.is_(None), Classroom.faculty_id == lec.faculty_id),
            )
        ).unique()
    )
    slot = S.slot_of(lec)
    busy = db.scalars(
        select(Allocation)
        .join(Lecture, Allocation.lecture_id == Lecture.id)
        .where(
            Allocation.status == "active",
            Allocation.lecture_id != lec.id,
            Lecture.deleted_at.is_(None),
            Lecture.day == lec.day,
            Lecture.start_time < lec.end_time,
            Lecture.end_time > lec.start_time,
        )
    ).unique()
    by_room: dict[int, list[Allocation]] = defaultdict(list)
    for a in busy:
        by_room[a.classroom_id].append(a)

    current = S.active_allocation(db, lec.id)
    current_id = current.classroom_id if current else None

    suitable, undersized, with_conflict = [], [], []
    for room in rooms:
        conflicts = S.conflict_details(by_room.get(room.id, []), slot)
        entry = _room_entry(room, lec, conflicts, current_id)
        if conflicts:
            with_conflict.append(entry)
        elif entry["shortfall"] == 0:
            suitable.append(entry)
        else:
            undersized.append(entry)

    key = lambda e: rank_key(  # noqa: E731
        e["classroom"]["faculty"]["id"] if e["classroom"]["faculty"] else None,
        lec.faculty_id, e["classroom"]["capacity"], e["classroom"]["name"],
    )
    suitable.sort(key=key)
    with_conflict.sort(key=lambda e: (e["shortfall"] > 0, *key(e)))
    # D5: only when nothing fits, offer the largest free rooms first, each with its shortfall.
    undersized = sorted(undersized, key=lambda e: (-e["classroom"]["capacity"], e["classroom"]["name"].lower()))
    return {
        "suitable": suitable,
        "undersized": undersized if not suitable else [],
        "with_conflict": with_conflict,
    }


def allocate(
    db: Session,
    admin: Administrator,
    lecture_id: int,
    classroom_id: int,
    acknowledge_capacity: bool,
    confirm_conflict: bool,
) -> None:
    lec = S.lock_lecture(db, lecture_id)
    room = S.lock_classroom(db, classroom_id)

    if not room.is_active:
        raise api_error(status.HTTP_422_UNPROCESSABLE_CONTENT, "inactive_classroom", f"{room.name} is inactive")
    # SRS 5.4: hard block, no override.
    if not faculty_allowed(room.faculty_id, lec.faculty_id):
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "faculty_mismatch",
            f"{room.name} belongs to {room.faculty.name} and cannot be used by {lec.faculty.name} lectures.",
        )
    # SRS 5.1: hard block. D1 prevents clashes at save time; re-checked here as a safety net.
    S.raise_teacher_clash(S.teacher_clashes(db, lec.teacher_id, lec.day, lec.start_time, lec.end_time, lec.id))

    current = S.active_allocation(db, lec.id)
    if current and current.classroom_id == room.id:
        raise api_error(status.HTTP_409_CONFLICT, "already_allocated", f"The lecture is already in {room.name}")

    # Overridable warnings: capacity (3.2) and classroom conflict (5.2).
    warnings = S.room_warnings(db, S.slot_of(lec), room)
    has_cap = any(w["type"] == "capacity" for w in warnings)
    has_conf = any(w["type"] == "classroom_conflict" for w in warnings)
    unconfirmed = [
        w for w in warnings
        if (w["type"] == "capacity" and not acknowledge_capacity)
        or (w["type"] == "classroom_conflict" and not confirm_conflict)
    ]
    if unconfirmed:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "confirmation_required",
            "Please review the warnings and confirm to continue.",
            warnings=warnings,
        )

    previous_id = None
    if current:
        previous_id = current.classroom_id
        current.status = "cancelled"
        current.cancelled_at = datetime.now(UTC)
        db.flush()

    db.add(
        Allocation(
            lecture_id=lec.id,
            classroom_id=room.id,
            capacity_warning_acknowledged=has_cap,
            conflict_override_confirmed=has_conf,
        )
    )
    S.log_history(
        db, admin, lec.id,
        "CHANGE" if current else "ALLOCATE",
        previous_id, room.id,
        conflict_override=has_conf, capacity_acknowledged=has_cap,
    )
    db.commit()


def cancel_allocation(db: Session, admin: Administrator, lecture_id: int) -> None:
    lec = S.lock_lecture(db, lecture_id)
    current = S.active_allocation(db, lec.id)
    if current is None:
        raise api_error(status.HTTP_409_CONFLICT, "not_allocated", "The lecture has no classroom to cancel")
    S.cancel(db, admin, current)
    db.commit()
