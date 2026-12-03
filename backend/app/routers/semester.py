"""End of semester: free every classroom in one action, optionally removing the semester's lectures.

Teachers, classrooms and faculties are kept. Allocation history is kept as the permanent record.
"""

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, insert, select, update

from app.common import api_error
from app.deps import CurrentAdmin, DbSession
from app.models import Allocation, AllocationHistory, Lecture

router = APIRouter(prefix="/api/semester", tags=["semester"])

CONFIRM_TEXT = "CLOSE SEMESTER"


class SemesterSummary(BaseModel):
    lectures: int
    assigned_lectures: int
    occupied_classrooms: int


class CloseSemesterIn(BaseModel):
    label: str = Field(min_length=1, max_length=60, description="For example 'Fall 2026'; written into the history")
    lectures: Literal["keep", "delete"]
    confirm: str = Field(description=f"Must be '{CONFIRM_TEXT}'")

    @field_validator("label")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("must not be blank")
        return v


class CloseSemesterOut(BaseModel):
    freed_allocations: int
    deleted_lectures: int


def _active_allocations():
    return (
        select(Allocation)
        .join(Lecture, Allocation.lecture_id == Lecture.id)
        .where(Allocation.status == "active", Lecture.deleted_at.is_(None))
    )


@router.get("/summary", response_model=SemesterSummary)
def summary(db: DbSession, _: CurrentAdmin) -> SemesterSummary:
    active = _active_allocations().subquery()
    return SemesterSummary(
        lectures=db.scalar(select(func.count()).select_from(Lecture).where(Lecture.deleted_at.is_(None))) or 0,
        assigned_lectures=db.scalar(select(func.count()).select_from(active)) or 0,
        occupied_classrooms=db.scalar(select(func.count(func.distinct(active.c.classroom_id)))) or 0,
    )


@router.post("/close", response_model=CloseSemesterOut)
def close_semester(body: CloseSemesterIn, db: DbSession, admin: CurrentAdmin) -> CloseSemesterOut:
    if body.confirm.strip().upper() != CONFIRM_TEXT:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "confirmation_text_mismatch",
            f"Type {CONFIRM_TEXT} to confirm.",
        )
    now = datetime.now(UTC)
    note = f"End of semester: {body.label}"

    # One UPDATE frees every room; each freed allocation gets a CANCEL history row.
    freed = db.execute(
        update(Allocation)
        .where(Allocation.status == "active")
        .values(status="cancelled", cancelled_at=now)
        .returning(Allocation.lecture_id, Allocation.classroom_id),
        execution_options={"synchronize_session": False},
    ).all()
    if freed:
        db.execute(
            insert(AllocationHistory),
            [
                {
                    "lecture_id": r.lecture_id,
                    "previous_classroom_id": r.classroom_id,
                    "new_classroom_id": None,
                    "action_type": "CANCEL",
                    "note": note,
                    "administrator_id": admin.id,
                }
                for r in freed
            ],
        )

    deleted = 0
    if body.lectures == "delete":
        deleted = db.execute(
            update(Lecture).where(Lecture.deleted_at.is_(None)).values(deleted_at=now),
            execution_options={"synchronize_session": False},
        ).rowcount
    db.commit()
    db.expire_all()
    return CloseSemesterOut(freed_allocations=len(freed), deleted_lectures=deleted)
