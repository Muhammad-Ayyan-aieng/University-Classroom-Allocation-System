"""Dashboard statistics and reports (SRS sections 7 and 9).

Data is loaded with a few set-based queries and aggregated in Python; at the target scale
(<=300 rooms, <=5,000 lectures) this is fast and keeps the logic readable and testable.
"""

from collections import defaultdict
from itertools import combinations
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import MINUTES_PER_WEEK, TEACHING_DAYS
from app.models import Allocation, Classroom, Faculty, Lecture, Teacher
from app.services.rules import capacity_shortfall, merged_minutes, overlaps

DAY_ORDER = {d: i for i, d in enumerate(TEACHING_DAYS)}


def _fmt(t) -> str:
    return t.strftime("%H:%M")


def live_lectures(db: Session, faculty_id=None, teacher_id=None, day=None) -> list[Lecture]:
    q = select(Lecture).where(Lecture.deleted_at.is_(None))
    if faculty_id is not None:
        q = q.where(Lecture.faculty_id == faculty_id)
    if teacher_id is not None:
        q = q.where(Lecture.teacher_id == teacher_id)
    if day is not None:
        q = q.where(Lecture.day == day)
    return sorted(db.scalars(q).unique(), key=lambda x: (DAY_ORDER[x.day], x.start_time, x.subject_name.lower()))


def active_allocs(db: Session) -> list[Allocation]:
    return list(
        db.scalars(
            select(Allocation)
            .join(Lecture, Allocation.lecture_id == Lecture.id)
            .where(Allocation.status == "active", Lecture.deleted_at.is_(None))
        ).unique()
    )


def live_rooms(db: Session, active_only: bool = False) -> list[Classroom]:
    q = select(Classroom).where(Classroom.deleted_at.is_(None)).order_by(Classroom.name)
    if active_only:
        q = q.where(Classroom.is_active.is_(True))
    return list(db.scalars(q).unique())


def _lecture_row(lec: Lecture, alloc: Allocation | None) -> dict[str, Any]:
    return {
        "lecture_id": lec.id,
        "subject_name": lec.subject_name,
        "faculty": lec.faculty.name,
        "teacher": lec.teacher.name,
        "day": lec.day,
        "start_time": _fmt(lec.start_time),
        "end_time": _fmt(lec.end_time),
        "student_count": lec.student_count,
        "status": "assigned" if alloc else "unassigned",
        "classroom": alloc.classroom.name if alloc else None,
        "capacity": alloc.classroom.capacity if alloc else None,
    }


# ---------- Utilization ----------

def room_utilization(db: Session, day: str | None = None, faculty_id: int | None = None,
                     classroom_id: int | None = None, allocs: list[Allocation] | None = None,
                     rooms: list[Classroom] | None = None) -> list[dict[str, Any]]:
    """SRS 9 definition: covered minutes / available minutes (overlaps counted once)."""
    allocs = active_allocs(db) if allocs is None else allocs
    rooms = live_rooms(db, active_only=True) if rooms is None else [r for r in rooms if r.is_active]
    by_room: dict[int, list[Allocation]] = defaultdict(list)
    for a in allocs:
        if day is None or a.lecture.day == day:
            by_room[a.classroom_id].append(a)
    available = MINUTES_PER_WEEK if day is None else MINUTES_PER_WEEK // len(TEACHING_DAYS)
    rows = []
    for room in rooms:
        if faculty_id is not None and room.faculty_id != faculty_id:
            continue
        if classroom_id is not None and room.id != classroom_id:
            continue
        items = by_room.get(room.id, [])
        per_day: dict[str, list] = defaultdict(list)
        for a in items:
            per_day[a.lecture.day].append((a.lecture.start_time, a.lecture.end_time))
        booked = sum(merged_minutes(v) for v in per_day.values())
        occupancy = (
            round(100 * sum(a.lecture.student_count / room.capacity for a in items) / len(items), 1) if items else None
        )
        rows.append({
            "classroom_id": room.id,
            "classroom": room.name,
            "faculty": room.faculty.name if room.faculty else "Shared",
            "capacity": room.capacity,
            "lectures": len(items),
            "booked_minutes": booked,
            "available_minutes": available,
            "utilization_pct": round(100 * booked / available, 1),
            "avg_seat_occupancy_pct": occupancy,
        })
    return rows


def overall_utilization(rows: list[dict[str, Any]]) -> float:
    total_available = sum(r["available_minutes"] for r in rows)
    return round(100 * sum(r["booked_minutes"] for r in rows) / total_available, 1) if total_available else 0.0


# ---------- Reports ----------

def faculty_allocation_report(db: Session, faculty_id: int | None = None) -> list[dict[str, Any]]:
    allocs = {a.lecture_id: a for a in active_allocs(db)}
    q = select(Faculty).where(Faculty.deleted_at.is_(None)).order_by(Faculty.name)
    if faculty_id is not None:
        q = q.where(Faculty.id == faculty_id)
    rows = []
    rooms = live_rooms(db)
    for f in db.scalars(q):
        lecs = live_lectures(db, faculty_id=f.id)
        assigned = [allocs[x.id] for x in lecs if x.id in allocs]
        rows.append({
            "faculty_id": f.id,
            "faculty": f.name,
            "is_active": f.is_active,
            "own_classrooms": sum(1 for r in rooms if r.faculty_id == f.id),
            "lectures": len(lecs),
            "assigned": len(assigned),
            "unassigned": len(lecs) - len(assigned),
            "in_own_classrooms": sum(1 for a in assigned if a.classroom.faculty_id == f.id),
            "in_shared_classrooms": sum(1 for a in assigned if a.classroom.faculty_id is None),
            "classrooms_used": len({a.classroom_id for a in assigned}),
        })
    return rows


def weekly_report(db: Session, faculty_id=None, teacher_id=None, classroom_id=None, day=None,
                  status: str | None = None) -> list[dict[str, Any]]:
    allocs = {a.lecture_id: a for a in active_allocs(db)}
    rows = []
    for lec in live_lectures(db, faculty_id, teacher_id, day):
        a = allocs.get(lec.id)
        if classroom_id is not None and (a is None or a.classroom_id != classroom_id):
            continue
        row = _lecture_row(lec, a)
        if status and row["status"] != status:
            continue
        rows.append(row)
    return rows


def capacity_mismatch_report(db: Session, faculty_id=None, classroom_id=None, day=None) -> list[dict[str, Any]]:
    rows = []
    for a in active_allocs(db):
        lec, room = a.lecture, a.classroom
        if faculty_id is not None and lec.faculty_id != faculty_id:
            continue
        if classroom_id is not None and room.id != classroom_id:
            continue
        if day is not None and lec.day != day:
            continue
        short = capacity_shortfall(room.capacity, lec.student_count)
        if short:
            rows.append({**_lecture_row(lec, a), "shortfall": short,
                         "acknowledged": a.capacity_warning_acknowledged})
    return sorted(rows, key=lambda r: -r["shortfall"])


def conflict_report(db: Session, faculty_id=None, classroom_id=None, day=None) -> list[dict[str, Any]]:
    groups: dict[tuple[int, str], list[Allocation]] = defaultdict(list)
    for a in active_allocs(db):
        groups[(a.classroom_id, a.lecture.day)].append(a)
    rows = []
    for (room_id, d), items in groups.items():
        if classroom_id is not None and room_id != classroom_id:
            continue
        if day is not None and d != day:
            continue
        items.sort(key=lambda a: a.lecture.start_time)
        for x, y in combinations(items, 2):
            lx, ly = x.lecture, y.lecture
            if not overlaps(lx.start_time, lx.end_time, ly.start_time, ly.end_time):
                continue
            if faculty_id is not None and faculty_id not in (lx.faculty_id, ly.faculty_id):
                continue
            rows.append({
                "classroom": x.classroom.name,
                "day": d,
                "overlap": f"{_fmt(max(lx.start_time, ly.start_time))}–{_fmt(min(lx.end_time, ly.end_time))}",
                "first": _lecture_row(lx, x),
                "second": _lecture_row(ly, y),
            })
    return sorted(rows, key=lambda r: (r["classroom"], DAY_ORDER[r["day"]], r["overlap"]))


# ---------- Dashboard ----------

def dashboard(db: Session) -> dict[str, Any]:
    lectures = live_lectures(db)
    allocs = active_allocs(db)
    allocated_ids = {a.lecture_id for a in allocs}
    assigned = sum(1 for x in lectures if x.id in allocated_ids)
    rooms = live_rooms(db)
    util_rows = room_utilization(db, allocs=allocs, rooms=rooms)
    teachers = db.scalars(select(Teacher).where(Teacher.deleted_at.is_(None))).all()
    faculties = db.scalars(select(Faculty).where(Faculty.deleted_at.is_(None))).all()

    per_day = []
    active_rooms = [r for r in rooms if r.is_active]
    for d in TEACHING_DAYS:
        day_rows = room_utilization(db, day=d, allocs=allocs, rooms=rooms)
        per_day.append({
            "day": d,
            "lectures": sum(1 for x in lectures if x.day == d),
            "unused_classrooms": sum(1 for r in day_rows if r["lectures"] == 0),
            "utilization_pct": overall_utilization(day_rows),
        })

    return {
        "totals": {
            "faculties": len(faculties),
            "classrooms": len(rooms),
            "active_classrooms": len(active_rooms),
            "shared_classrooms": sum(1 for r in rooms if r.faculty_id is None),
            "teachers": len(teachers),
            "lectures": len(lectures),
            "assigned": assigned,
            "unassigned": len(lectures) - assigned,
            "utilization_pct": overall_utilization(util_rows),
        },
        "faculties": faculty_allocation_report(db),
        "availability": per_day,
    }
