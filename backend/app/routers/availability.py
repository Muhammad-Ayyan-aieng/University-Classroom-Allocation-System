"""Free classroom finder: which classrooms are empty on a given day and time range.

(When a single classroom is free during the week is shown by the classroom timetable's free slots.)
"""

from datetime import time

from fastapi import APIRouter, Query, status
from pydantic import BaseModel
from sqlalchemy import select

from app.common import api_error
from app.config import DAY_END, DAY_START
from app.deps import CurrentAdmin, DbSession
from app.models import Allocation, Classroom, Lecture
from app.schemas import HHMM, Day
from app.services.rules import overlaps, within_teaching_hours

router = APIRouter(prefix="/api/availability", tags=["availability"])


class Booking(BaseModel):
    lecture_id: int
    subject_name: str
    teacher: str
    start_time: HHMM
    end_time: HHMM


class RoomAvailability(BaseModel):
    id: int
    name: str
    capacity: int
    faculty: str | None  # None = shared
    free_from: HHMM | None = None  # free rooms: the whole empty period around the requested time
    free_until: HHMM | None = None
    bookings: list[Booking] = []  # busy rooms: what occupies the requested time


class FreeRooms(BaseModel):
    day: Day
    start: HHMM
    end: HHMM
    free: list[RoomAvailability]
    busy: list[RoomAvailability]


@router.get("/free-rooms", response_model=FreeRooms)
def free_rooms(
    db: DbSession,
    _: CurrentAdmin,
    day: Day,
    start: time,
    end: time,
    faculty_id: int | None = Query(None, description="Only rooms this faculty may use: its own and shared rooms"),
    min_capacity: int | None = Query(None, ge=1),
) -> FreeRooms:
    if end <= start:
        raise api_error(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_time_range", "End time must be later than start time")
    if not within_teaching_hours(start, end):
        raise api_error(status.HTTP_422_UNPROCESSABLE_CONTENT, "outside_teaching_hours", "Times must be between 08:30 and 17:35")

    rooms_q = select(Classroom).where(Classroom.deleted_at.is_(None), Classroom.is_active.is_(True))
    if faculty_id is not None:
        rooms_q = rooms_q.where((Classroom.faculty_id == faculty_id) | Classroom.faculty_id.is_(None))
    if min_capacity is not None:
        rooms_q = rooms_q.where(Classroom.capacity >= min_capacity)
    rooms = db.scalars(rooms_q).all()

    # All active bookings of that day, grouped by classroom (one query).
    rows = db.execute(
        select(Allocation.classroom_id, Lecture)
        .join(Lecture, Allocation.lecture_id == Lecture.id)
        .where(Allocation.status == "active", Lecture.deleted_at.is_(None), Lecture.day == day)
    ).all()
    by_room: dict[int, list[Lecture]] = {}
    for room_id, lec in rows:
        by_room.setdefault(room_id, []).append(lec)

    free, busy = [], []
    for room in rooms:
        day_lectures = sorted(by_room.get(room.id, []), key=lambda lec: lec.start_time)
        entry = RoomAvailability(
            id=room.id, name=room.name, capacity=room.capacity,
            faculty=room.faculty.name if room.faculty else None,
        )
        clashing = [lec for lec in day_lectures if overlaps(start, end, lec.start_time, lec.end_time)]
        if clashing:
            entry.bookings = [
                Booking(lecture_id=lec.id, subject_name=lec.subject_name, teacher=lec.teacher.name,
                        start_time=lec.start_time, end_time=lec.end_time)
                for lec in clashing
            ]
            busy.append(entry)
        else:
            entry.free_from = max([lec.end_time for lec in day_lectures if lec.end_time <= start], default=DAY_START)
            entry.free_until = min([lec.start_time for lec in day_lectures if lec.start_time >= end], default=DAY_END)
            free.append(entry)

    free.sort(key=lambda r: (r.capacity, r.name.lower()))
    busy.sort(key=lambda r: r.name.lower())
    return FreeRooms(day=day, start=start, end=end, free=free, busy=busy)
