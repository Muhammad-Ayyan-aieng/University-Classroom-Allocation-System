from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.deps import CurrentAdmin, DbSession
from app.models import AllocationHistory, Lecture

router = APIRouter(prefix="/api/history", tags=["history"])

Action = Literal["ALLOCATE", "CHANGE", "CANCEL", "REVALIDATE_KEEP"]


class HistoryItem(BaseModel):
    id: int
    action_type: Action
    action_timestamp: datetime
    lecture_id: int
    lecture: str
    day: str
    time: str
    previous_classroom: str | None
    new_classroom: str | None
    conflict_override: bool
    capacity_acknowledged: bool
    administrator: str
    note: str | None


class HistoryPage(BaseModel):
    total: int
    items: list[HistoryItem]


def to_item(h: AllocationHistory) -> HistoryItem:
    lec = h.lecture
    return HistoryItem(
        id=h.id,
        action_type=h.action_type,
        action_timestamp=h.action_timestamp,
        lecture_id=lec.id,
        lecture=lec.subject_name,
        day=lec.day,
        time=f"{lec.start_time:%H:%M}–{lec.end_time:%H:%M}",
        previous_classroom=h.previous_classroom.name if h.previous_classroom else None,
        new_classroom=h.new_classroom.name if h.new_classroom else None,
        conflict_override=h.conflict_override,
        capacity_acknowledged=h.capacity_acknowledged,
        administrator=h.administrator.username,
        note=h.note,
    )


@router.get("", response_model=HistoryPage)
def list_history(
    db: DbSession,
    _: CurrentAdmin,
    lecture_id: int | None = None,
    classroom_id: int | None = None,
    faculty_id: int | None = None,
    action_type: Action | None = None,
    overrides_only: bool = False,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> HistoryPage:
    """Read-only: history records are never edited or deleted (SRS 8)."""
    q = select(AllocationHistory).join(Lecture, AllocationHistory.lecture_id == Lecture.id)
    if lecture_id is not None:
        q = q.where(AllocationHistory.lecture_id == lecture_id)
    if classroom_id is not None:
        q = q.where(
            (AllocationHistory.previous_classroom_id == classroom_id)
            | (AllocationHistory.new_classroom_id == classroom_id)
        )
    if faculty_id is not None:
        q = q.where(Lecture.faculty_id == faculty_id)
    if action_type is not None:
        q = q.where(AllocationHistory.action_type == action_type)
    if overrides_only:
        q = q.where(AllocationHistory.conflict_override.is_(True))
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(
        q.order_by(AllocationHistory.action_timestamp.desc(), AllocationHistory.id.desc()).limit(limit).offset(offset)
    ).unique()
    return HistoryPage(total=total, items=[to_item(h) for h in rows])
