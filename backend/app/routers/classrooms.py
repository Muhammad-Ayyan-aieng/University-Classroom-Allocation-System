from datetime import UTC, datetime

from fastapi import APIRouter, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import allocations_for_classroom, api_error, get_live, raise_if_allocated
from app.deps import CurrentAdmin, DbSession
from app.models import Classroom, Faculty
from app.schemas import ClassroomIn, ClassroomOut, ClassroomUpdate

router = APIRouter(prefix="/api/classrooms", tags=["classrooms"])


def _check_name_free(db: Session, name: str, exclude_id: int | None = None) -> None:
    q = select(Classroom.id).where(func.lower(Classroom.name) == name.lower(), Classroom.deleted_at.is_(None))
    if exclude_id is not None:
        q = q.where(Classroom.id != exclude_id)
    if db.scalar(q) is not None:
        raise api_error(status.HTTP_409_CONFLICT, "duplicate_name", f"A classroom named '{name}' already exists")


def _active_faculty(db: Session, faculty_id: int) -> Faculty:
    f = get_live(db, Faculty, faculty_id, "Faculty")
    if not f.is_active:
        raise api_error(status.HTTP_422_UNPROCESSABLE_CONTENT, "inactive_faculty", f"Faculty '{f.name}' is inactive")
    return f


@router.get("", response_model=list[ClassroomOut])
def list_classrooms(
    db: DbSession,
    _: CurrentAdmin,
    faculty_id: int | None = None,
    shared: bool | None = None,
    include_inactive: bool = True,
) -> list[Classroom]:
    q = select(Classroom).where(Classroom.deleted_at.is_(None)).order_by(Classroom.name)
    if faculty_id is not None:
        q = q.where(Classroom.faculty_id == faculty_id)
    if shared is True:
        q = q.where(Classroom.faculty_id.is_(None))
    elif shared is False:
        q = q.where(Classroom.faculty_id.is_not(None))
    if not include_inactive:
        q = q.where(Classroom.is_active.is_(True))
    return list(db.scalars(q).unique())


@router.post("", response_model=ClassroomOut, status_code=status.HTTP_201_CREATED)
def create_classroom(body: ClassroomIn, db: DbSession, _: CurrentAdmin) -> Classroom:
    _check_name_free(db, body.name)
    if body.faculty_id is not None:
        _active_faculty(db, body.faculty_id)
    c = Classroom(name=body.name, capacity=body.capacity, faculty_id=body.faculty_id)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@router.get("/{classroom_id}", response_model=ClassroomOut)
def get_classroom(classroom_id: int, db: DbSession, _: CurrentAdmin) -> Classroom:
    return get_live(db, Classroom, classroom_id, "Classroom")


@router.patch("/{classroom_id}", response_model=ClassroomOut)
def update_classroom(classroom_id: int, body: ClassroomUpdate, db: DbSession, _: CurrentAdmin) -> Classroom:
    c = db.scalar(
        select(Classroom).where(Classroom.id == classroom_id, Classroom.deleted_at.is_(None)).with_for_update(of=Classroom)
    )
    if c is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", f"Classroom {classroom_id} not found")
    allocs = allocations_for_classroom(db, c.id)

    if body.name is not None:
        _check_name_free(db, body.name, exclude_id=c.id)
        c.name = body.name

    if body.capacity is not None and body.capacity < c.capacity:
        too_big = [a for a in allocs if a.lecture.student_count > body.capacity]
        raise_if_allocated(
            too_big,
            f"Capacity {body.capacity} is below the student count of lectures allocated here. "
            "Reassign or cancel them first.",
        )
    if body.capacity is not None:
        c.capacity = body.capacity

    # Ownership change: every allocated lecture must still be allowed in this room (SRS 5.4).
    new_faculty_id = c.faculty_id
    if body.make_shared:
        new_faculty_id = None
    elif body.faculty_id is not None:
        _active_faculty(db, body.faculty_id)
        new_faculty_id = body.faculty_id
    if new_faculty_id != c.faculty_id:
        if new_faculty_id is not None:
            raise_if_allocated(
                [a for a in allocs if a.lecture.faculty_id != new_faculty_id],
                "Lectures of other faculties are allocated to this classroom. Reassign or cancel them first.",
            )
        c.faculty_id = new_faculty_id

    if body.is_active is False and c.is_active:
        raise_if_allocated(allocs, "This classroom has allocated lectures. Reassign or cancel them first.")
    if body.is_active is not None:
        c.is_active = body.is_active

    db.commit()
    db.refresh(c)
    return c


@router.delete("/{classroom_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_classroom(classroom_id: int, db: DbSession, _: CurrentAdmin) -> None:
    c = get_live(db, Classroom, classroom_id, "Classroom")
    raise_if_allocated(
        allocations_for_classroom(db, c.id),
        "This classroom has allocated lectures. Reassign or cancel them first.",
    )
    c.deleted_at = datetime.now(UTC)
    db.commit()
