from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import api_error, get_live
from app.deps import CurrentAdmin, DbSession
from app.models import Allocation, Faculty, Lecture, Teacher
from app.schemas import Day, LectureIn, LectureOut, LectureUpdate
from app.services import scheduling as S
from app.services.rules import faculty_allowed, within_teaching_hours

router = APIRouter(prefix="/api/lectures", tags=["lectures"])


def lecture_out(lec: Lecture, alloc: Allocation | None) -> LectureOut:
    return LectureOut.model_validate(
        {
            "id": lec.id,
            "subject_name": lec.subject_name,
            "teacher": lec.teacher,
            "faculty": lec.faculty,
            "student_count": lec.student_count,
            "day": lec.day,
            "start_time": lec.start_time,
            "end_time": lec.end_time,
            "status": "assigned" if alloc else "unassigned",
            "classroom": alloc.classroom if alloc else None,
            "created_at": lec.created_at,
            "updated_at": lec.updated_at,
        }
    )


def query_lectures(
    db: Session,
    faculty_id: int | None = None,
    teacher_id: int | None = None,
    classroom_id: int | None = None,
    day: str | None = None,
    status_filter: str | None = None,
) -> list[LectureOut]:
    q = select(Lecture).where(Lecture.deleted_at.is_(None))
    if faculty_id is not None:
        q = q.where(Lecture.faculty_id == faculty_id)
    if teacher_id is not None:
        q = q.where(Lecture.teacher_id == teacher_id)
    if day is not None:
        q = q.where(Lecture.day == day)
    if classroom_id is not None:
        q = q.join(Allocation, Allocation.lecture_id == Lecture.id).where(
            Allocation.classroom_id == classroom_id, Allocation.status == "active"
        )
    lectures = list(db.scalars(q).unique())
    allocs = S.active_allocations_for(db, [lec.id for lec in lectures])
    order = {d: i for i, d in enumerate(("MON", "TUE", "WED", "THU", "FRI"))}
    lectures.sort(key=lambda lec: (order[lec.day], lec.start_time, lec.subject_name.lower()))
    out = [lecture_out(lec, allocs.get(lec.id)) for lec in lectures]
    if status_filter:
        out = [lo for lo in out if lo.status == status_filter]
    return out


def _active(db: Session, model, obj_id: int, label: str):
    obj = get_live(db, model, obj_id, label)
    if not obj.is_active:
        raise api_error(status.HTTP_422_UNPROCESSABLE_CONTENT, f"inactive_{label.lower()}", f"{label} '{obj.name}' is inactive")
    return obj


def _validate_times(start, end) -> None:
    if end <= start:
        raise api_error(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_time_range", "End time must be later than start time")
    if not within_teaching_hours(start, end):
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "outside_teaching_hours",
            "Lectures must start and end between 08:30 and 17:35",
        )


def _lock_teacher(db: Session, teacher_id: int) -> None:
    """Serialise lecture writes per teacher so two requests cannot create a clash concurrently."""
    db.execute(select(Teacher.id).where(Teacher.id == teacher_id).with_for_update())


@router.get("", response_model=list[LectureOut])
def list_lectures(
    db: DbSession,
    _: CurrentAdmin,
    faculty_id: int | None = None,
    teacher_id: int | None = None,
    classroom_id: int | None = None,
    day: Day | None = None,
    status: Literal["assigned", "unassigned"] | None = None,
) -> list[LectureOut]:
    return query_lectures(db, faculty_id, teacher_id, classroom_id, day, status)


@router.post("", response_model=LectureOut, status_code=status.HTTP_201_CREATED)
def create_lecture(body: LectureIn, db: DbSession, _: CurrentAdmin) -> LectureOut:
    _active(db, Teacher, body.teacher_id, "Teacher")
    _active(db, Faculty, body.faculty_id, "Faculty")
    _validate_times(body.start_time, body.end_time)
    _lock_teacher(db, body.teacher_id)
    S.raise_teacher_clash(S.teacher_clashes(db, body.teacher_id, body.day, body.start_time, body.end_time, None))
    lec = Lecture(**body.model_dump())
    db.add(lec)
    db.commit()
    db.refresh(lec)
    return lecture_out(lec, None)


@router.get("/{lecture_id}", response_model=LectureOut)
def get_lecture(lecture_id: int, db: DbSession, _: CurrentAdmin) -> LectureOut:
    lec = get_live(db, Lecture, lecture_id, "Lecture")
    return lecture_out(lec, S.active_allocation(db, lec.id))


@router.patch("/{lecture_id}", response_model=LectureOut)
def update_lecture(lecture_id: int, body: LectureUpdate, db: DbSession, admin: CurrentAdmin) -> LectureOut:
    lec = S.lock_lecture(db, lecture_id)
    changes = body.model_dump(exclude_unset=True, exclude={"on_warning"})

    if "teacher_id" in changes and changes["teacher_id"] != lec.teacher_id:
        _active(db, Teacher, changes["teacher_id"], "Teacher")
    if "faculty_id" in changes and changes["faculty_id"] != lec.faculty_id:
        _active(db, Faculty, changes["faculty_id"], "Faculty")
    for key in ("teacher_id", "faculty_id", "student_count", "day", "start_time", "end_time"):
        if key in changes and changes[key] is None:
            raise api_error(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_value", f"{key} cannot be empty")

    new = {k: changes.get(k, getattr(lec, k)) for k in
           ("subject_name", "teacher_id", "faculty_id", "student_count", "day", "start_time", "end_time")}
    if new["subject_name"] is None:
        new["subject_name"] = lec.subject_name
    _validate_times(new["start_time"], new["end_time"])

    # D1: teacher clash is a hard block, checked on every edit.
    _lock_teacher(db, new["teacher_id"])
    S.raise_teacher_clash(
        S.teacher_clashes(db, new["teacher_id"], new["day"], new["start_time"], new["end_time"], lec.id)
    )

    alloc = S.active_allocation(db, lec.id)
    affects_room = any(new[k] != getattr(lec, k) for k in
                       ("faculty_id", "student_count", "day", "start_time", "end_time"))
    if alloc and affects_room:
        # D2: re-validate against the current classroom.
        room = S.lock_classroom(db, alloc.classroom_id)
        slot = S.Slot(lec.id, new["faculty_id"], new["student_count"], new["day"], new["start_time"], new["end_time"])
        warnings = S.room_warnings(db, slot, room)
        faculty_ok = faculty_allowed(room.faculty_id, new["faculty_id"])
        if not faculty_ok:
            warnings.insert(0, {
                "type": "faculty",
                "message": f"{room.name} belongs to another faculty. The allocation must be cancelled.",
            })
        if warnings:
            if body.on_warning is None:
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "confirmation_required",
                    "This change causes problems with the lecture's current classroom.",
                    warnings=warnings,
                    allowed_actions=["unassign"] if not faculty_ok else ["keep", "unassign"],
                )
            if body.on_warning == "keep" and not faculty_ok:
                raise api_error(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "faculty_mismatch",
                    "Faculty restrictions cannot be overridden; the allocation must be cancelled.",
                )
            if body.on_warning == "unassign":
                S.cancel(db, admin, alloc, note="Cancelled after lecture edit")
                alloc = None
            else:
                cap = any(w["type"] == "capacity" for w in warnings)
                conf = any(w["type"] == "classroom_conflict" for w in warnings)
                alloc.capacity_warning_acknowledged = cap
                alloc.conflict_override_confirmed = conf
                S.log_history(db, admin, lec.id, "REVALIDATE_KEEP", room.id, room.id,
                              conflict_override=conf, capacity_acknowledged=cap,
                              note="Classroom kept after lecture edit despite warnings")

    for k, v in new.items():
        setattr(lec, k, v)
    db.commit()
    db.refresh(lec)
    return lecture_out(lec, S.active_allocation(db, lec.id))


@router.delete("/{lecture_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lecture(lecture_id: int, db: DbSession, admin: CurrentAdmin) -> None:
    lec = S.lock_lecture(db, lecture_id)
    alloc = S.active_allocation(db, lec.id)
    if alloc:
        S.cancel(db, admin, alloc, note="Lecture deleted")
    lec.deleted_at = datetime.now(UTC)
    db.commit()
