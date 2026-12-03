from typing import Any, Literal

from fastapi import APIRouter
from sqlalchemy import select

from app.deps import CurrentAdmin, DbSession
from app.models import AllocationHistory
from app.routers.history import to_item
from app.schemas import Day
from app.services import stats

router = APIRouter(prefix="/api", tags=["dashboard & reports"])


@router.get("/dashboard")
def dashboard(db: DbSession, _: CurrentAdmin) -> dict[str, Any]:
    data = stats.dashboard(db)
    recent = db.scalars(
        select(AllocationHistory).order_by(AllocationHistory.action_timestamp.desc(), AllocationHistory.id.desc()).limit(10)
    ).unique()
    data["recent_activity"] = [to_item(h).model_dump(mode="json") for h in recent]
    return data


@router.get("/reports/faculty-allocation")
def faculty_allocation(db: DbSession, _: CurrentAdmin, faculty_id: int | None = None) -> list[dict[str, Any]]:
    return stats.faculty_allocation_report(db, faculty_id)


@router.get("/reports/classroom-utilization")
def classroom_utilization(
    db: DbSession, _: CurrentAdmin, faculty_id: int | None = None, classroom_id: int | None = None,
    day: Day | None = None,
) -> dict[str, Any]:
    rows = stats.room_utilization(db, day=day, faculty_id=faculty_id, classroom_id=classroom_id)
    return {"overall_utilization_pct": stats.overall_utilization(rows), "rows": rows}


@router.get("/reports/teacher-schedule")
def teacher_schedule(
    db: DbSession, _: CurrentAdmin, teacher_id: int | None = None, day: Day | None = None,
) -> list[dict[str, Any]]:
    rows = stats.weekly_report(db, teacher_id=teacher_id, day=day)
    return sorted(rows, key=lambda r: r["teacher"].lower())


@router.get("/reports/weekly-allocation")
def weekly_allocation(
    db: DbSession, _: CurrentAdmin, faculty_id: int | None = None, teacher_id: int | None = None,
    classroom_id: int | None = None, day: Day | None = None,
) -> list[dict[str, Any]]:
    return stats.weekly_report(db, faculty_id, teacher_id, classroom_id, day)


@router.get("/reports/assignment-status")
def assignment_status(
    db: DbSession, _: CurrentAdmin, faculty_id: int | None = None, teacher_id: int | None = None,
    day: Day | None = None, status: Literal["assigned", "unassigned"] | None = None,
) -> dict[str, Any]:
    rows = stats.weekly_report(db, faculty_id, teacher_id, None, day)
    assigned = sum(1 for r in rows if r["status"] == "assigned")
    unassigned = len(rows) - assigned
    if status:
        rows = [r for r in rows if r["status"] == status]
    return {"assigned": assigned, "unassigned": unassigned, "rows": rows}


@router.get("/reports/capacity-mismatch")
def capacity_mismatch(
    db: DbSession, _: CurrentAdmin, faculty_id: int | None = None, classroom_id: int | None = None,
    day: Day | None = None,
) -> list[dict[str, Any]]:
    return stats.capacity_mismatch_report(db, faculty_id, classroom_id, day)


@router.get("/reports/classroom-conflicts")
def classroom_conflicts(
    db: DbSession, _: CurrentAdmin, faculty_id: int | None = None, classroom_id: int | None = None,
    day: Day | None = None,
) -> list[dict[str, Any]]:
    return stats.conflict_report(db, faculty_id, classroom_id, day)
