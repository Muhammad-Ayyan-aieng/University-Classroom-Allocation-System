from datetime import time
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.common import get_live
from app.config import DAY_END, DAY_START, MINUTES_PER_DAY, TEACHING_DAYS
from app.deps import CurrentAdmin, DbSession
from app.models import Classroom, Faculty, Teacher
from app.routers.lectures import query_lectures
from app.schemas import HHMM, LectureOut
from app.services.rules import merged_minutes

router = APIRouter(prefix="/api/timetables", tags=["timetables"])

View = Literal["faculty", "classroom", "teacher"]


class FreeSlot(BaseModel):
    start: HHMM
    end: HHMM


class DayColumn(BaseModel):
    day: str
    lectures: list[LectureOut]
    free_slots: list[FreeSlot] | None = None  # classroom view only
    booked_minutes: int | None = None


class Timetable(BaseModel):
    view: View
    id: int
    title: str
    subtitle: str
    day_start: HHMM
    day_end: HHMM
    days: list[DayColumn]
    total: int
    assigned: int
    unassigned: int


def free_slots(busy: list[tuple[time, time]]) -> list[FreeSlot]:
    """Gaps between DAY_START and DAY_END not covered by any assigned lecture."""
    slots, cursor = [], DAY_START
    for s, e in sorted(busy):
        if s > cursor:
            slots.append(FreeSlot(start=cursor, end=s))
        cursor = max(cursor, e)
    if cursor < DAY_END:
        slots.append(FreeSlot(start=cursor, end=DAY_END))
    return slots


@router.get("/{view}/{obj_id}", response_model=Timetable)
def timetable(view: View, obj_id: int, db: DbSession, _: CurrentAdmin) -> Timetable:
    if view == "faculty":
        f = get_live(db, Faculty, obj_id, "Faculty")
        lectures = query_lectures(db, faculty_id=f.id)
        title, subtitle = f.name, "Faculty timetable"
    elif view == "teacher":
        t = get_live(db, Teacher, obj_id, "Teacher")
        lectures = query_lectures(db, teacher_id=t.id)
        title, subtitle = t.name, "Teacher timetable"
    else:
        c = get_live(db, Classroom, obj_id, "Classroom")
        lectures = query_lectures(db, classroom_id=c.id)
        owner = c.faculty.name if c.faculty else "Shared"
        title, subtitle = c.name, f"Classroom timetable · {owner} · {c.capacity} seats"

    days = []
    for d in TEACHING_DAYS:
        day_lectures = [lec for lec in lectures if lec.day == d]
        col = DayColumn(day=d, lectures=day_lectures)
        if view == "classroom":
            busy = [(lec.start_time, lec.end_time) for lec in day_lectures]
            col.free_slots = free_slots(busy)
            col.booked_minutes = min(merged_minutes(busy), MINUTES_PER_DAY)
        days.append(col)

    assigned = sum(1 for lec in lectures if lec.status == "assigned")
    return Timetable(
        view=view, id=obj_id, title=title, subtitle=subtitle, day_start=DAY_START, day_end=DAY_END,
        days=days, total=len(lectures), assigned=assigned, unassigned=len(lectures) - assigned,
    )
