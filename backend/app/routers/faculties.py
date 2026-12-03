from datetime import UTC, datetime

from fastapi import APIRouter, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import allocations_for_faculty, api_error, get_live, raise_if_allocated
from app.deps import CurrentAdmin, DbSession
from app.models import Classroom, Faculty, Lecture
from app.schemas import ClassroomOut, FacultyIn, FacultyOut, FacultyUpdate

router = APIRouter(prefix="/api/faculties", tags=["faculties"])


def _check_name_free(db: Session, name: str, exclude_id: int | None = None) -> None:
    q = select(Faculty.id).where(func.lower(Faculty.name) == name.lower(), Faculty.deleted_at.is_(None))
    if exclude_id is not None:
        q = q.where(Faculty.id != exclude_id)
    if db.scalar(q) is not None:
        raise api_error(status.HTTP_409_CONFLICT, "duplicate_name", f"A faculty named '{name}' already exists")


def _out(db: Session, f: Faculty) -> FacultyOut:
    count = db.scalar(
        select(func.count()).select_from(Classroom).where(
            Classroom.faculty_id == f.id, Classroom.deleted_at.is_(None)
        )
    )
    return FacultyOut.model_validate(f).model_copy(update={"classroom_count": count or 0})


@router.get("", response_model=list[FacultyOut])
def list_faculties(db: DbSession, _: CurrentAdmin, include_inactive: bool = True) -> list[FacultyOut]:
    q = select(Faculty).where(Faculty.deleted_at.is_(None)).order_by(Faculty.name)
    if not include_inactive:
        q = q.where(Faculty.is_active.is_(True))
    return [_out(db, f) for f in db.scalars(q)]


@router.post("", response_model=FacultyOut, status_code=status.HTTP_201_CREATED)
def create_faculty(body: FacultyIn, db: DbSession, _: CurrentAdmin) -> FacultyOut:
    _check_name_free(db, body.name)
    f = Faculty(name=body.name)
    db.add(f)
    db.commit()
    return _out(db, f)


@router.get("/{faculty_id}", response_model=FacultyOut)
def get_faculty(faculty_id: int, db: DbSession, _: CurrentAdmin) -> FacultyOut:
    return _out(db, get_live(db, Faculty, faculty_id, "Faculty"))


@router.patch("/{faculty_id}", response_model=FacultyOut)
def update_faculty(faculty_id: int, body: FacultyUpdate, db: DbSession, _: CurrentAdmin) -> FacultyOut:
    f = get_live(db, Faculty, faculty_id, "Faculty")
    if body.name is not None:
        _check_name_free(db, body.name, exclude_id=f.id)
        f.name = body.name
    if body.is_active is False and f.is_active:
        raise_if_allocated(
            allocations_for_faculty(db, f.id),
            "This faculty has assigned lectures or allocated classrooms. Reassign or cancel them first.",
        )
    if body.is_active is not None:
        f.is_active = body.is_active
    db.commit()
    return _out(db, f)


@router.delete("/{faculty_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_faculty(faculty_id: int, db: DbSession, _: CurrentAdmin) -> None:
    f = get_live(db, Faculty, faculty_id, "Faculty")
    in_use = db.scalar(
        select(func.count()).select_from(Lecture).where(Lecture.faculty_id == f.id, Lecture.deleted_at.is_(None))
    ) or db.scalar(
        select(func.count()).select_from(Classroom).where(
            Classroom.faculty_id == f.id, Classroom.deleted_at.is_(None)
        )
    )
    if in_use:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "in_use",
            "This faculty still has lectures or classrooms. Delete or move them first, or deactivate the faculty.",
        )
    f.deleted_at = datetime.now(UTC)
    db.commit()


@router.get("/{faculty_id}/classrooms", response_model=list[ClassroomOut])
def faculty_classrooms(faculty_id: int, db: DbSession, _: CurrentAdmin) -> list[Classroom]:
    get_live(db, Faculty, faculty_id, "Faculty")
    q = (
        select(Classroom)
        .where(Classroom.faculty_id == faculty_id, Classroom.deleted_at.is_(None))
        .order_by(Classroom.name)
    )
    return list(db.scalars(q).unique())
