from datetime import UTC, datetime

from fastapi import APIRouter, status
from sqlalchemy import func, select

from app.common import allocations_for_teacher, api_error, get_live, raise_if_allocated
from app.deps import CurrentAdmin, DbSession
from app.models import Lecture, Teacher
from app.schemas import TeacherIn, TeacherOut, TeacherUpdate

router = APIRouter(prefix="/api/teachers", tags=["teachers"])


@router.get("", response_model=list[TeacherOut])
def list_teachers(db: DbSession, _: CurrentAdmin, include_inactive: bool = True) -> list[Teacher]:
    q = select(Teacher).where(Teacher.deleted_at.is_(None)).order_by(Teacher.name)
    if not include_inactive:
        q = q.where(Teacher.is_active.is_(True))
    return list(db.scalars(q))


@router.post("", response_model=TeacherOut, status_code=status.HTTP_201_CREATED)
def create_teacher(body: TeacherIn, db: DbSession, _: CurrentAdmin) -> Teacher:
    # Names are not unique: two teachers can share a name; the ID tells them apart.
    x = Teacher(name=body.name)
    db.add(x)
    db.commit()
    db.refresh(x)
    return x


@router.get("/{teacher_id}", response_model=TeacherOut)
def get_teacher(teacher_id: int, db: DbSession, _: CurrentAdmin) -> Teacher:
    return get_live(db, Teacher, teacher_id, "Teacher")


@router.patch("/{teacher_id}", response_model=TeacherOut)
def update_teacher(teacher_id: int, body: TeacherUpdate, db: DbSession, _: CurrentAdmin) -> Teacher:
    x = get_live(db, Teacher, teacher_id, "Teacher")
    if body.name is not None:
        x.name = body.name
    if body.is_active is False and x.is_active:
        raise_if_allocated(
            allocations_for_teacher(db, x.id),
            "This teacher has assigned lectures. Reassign or cancel them first.",
        )
    if body.is_active is not None:
        x.is_active = body.is_active
    db.commit()
    db.refresh(x)
    return x


@router.delete("/{teacher_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_teacher(teacher_id: int, db: DbSession, _: CurrentAdmin) -> None:
    x = get_live(db, Teacher, teacher_id, "Teacher")
    has_lectures = db.scalar(
        select(func.count()).select_from(Lecture).where(Lecture.teacher_id == x.id, Lecture.deleted_at.is_(None))
    )
    if has_lectures:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "in_use",
            "This teacher still has lectures. Delete or reassign them first, or deactivate the teacher.",
        )
    x.deleted_at = datetime.now(UTC)
    db.commit()
