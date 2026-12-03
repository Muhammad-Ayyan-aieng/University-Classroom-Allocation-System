from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from app.common import get_live
from app.deps import CurrentAdmin, DbSession
from app.models import Lecture
from app.routers.lectures import lecture_out
from app.schemas import LectureOut
from app.services import allocation as A
from app.services import scheduling as S

router = APIRouter(prefix="/api/allocations", tags=["allocations"])


class AllocateIn(BaseModel):
    lecture_id: int
    classroom_id: int
    acknowledge_capacity: bool = False
    confirm_conflict: bool = False


class RecommendationsOut(BaseModel):
    lecture: LectureOut
    suitable: list[dict[str, Any]]
    undersized: list[dict[str, Any]]
    with_conflict: list[dict[str, Any]]


@router.get("/recommendations/{lecture_id}", response_model=RecommendationsOut)
def recommendations(lecture_id: int, db: DbSession, _: CurrentAdmin) -> RecommendationsOut:
    lec = get_live(db, Lecture, lecture_id, "Lecture")
    return RecommendationsOut(lecture=lecture_out(lec, S.active_allocation(db, lec.id)), **A.recommend(db, lec))


@router.post("", response_model=LectureOut)
def allocate(body: AllocateIn, db: DbSession, admin: CurrentAdmin) -> LectureOut:
    """Final, administrator-confirmed allocation (or classroom change) of one lecture."""
    A.allocate(db, admin, body.lecture_id, body.classroom_id, body.acknowledge_capacity, body.confirm_conflict)
    lec = get_live(db, Lecture, body.lecture_id, "Lecture")
    return lecture_out(lec, S.active_allocation(db, lec.id))


@router.delete("/{lecture_id}", response_model=LectureOut)
def cancel(lecture_id: int, db: DbSession, admin: CurrentAdmin) -> LectureOut:
    """Cancel a lecture's allocation; the lecture returns to the unassigned list (SRS 4.3)."""
    A.cancel_allocation(db, admin, lecture_id)
    lec = get_live(db, Lecture, lecture_id, "Lecture")
    return lecture_out(lec, None)
