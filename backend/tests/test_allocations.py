import time as clock

import pytest
from sqlalchemy import insert, select

from app.models import Allocation, AllocationHistory, Classroom, Lecture, Teacher
from tests import factories as F


@pytest.fixture
def world(db):
    eng = F.faculty(db, "Engineering")
    biz = F.faculty(db, "Business")
    ada = F.teacher(db, "Dr. Ada")
    bob = F.teacher(db, "Bob")
    rooms = {
        "E-35": F.classroom(db, "E-35", 35, eng.id),
        "E-60": F.classroom(db, "E-60", 60, eng.id),
        "S-32": F.classroom(db, "S-32", 32),
        "S-100": F.classroom(db, "S-100", 100),
        "B-30": F.classroom(db, "B-30", 30, biz.id),
        "S-off": F.classroom(db, "S-off", 50, is_active=False),
    }
    return {"eng": eng, "biz": biz, "ada": ada, "bob": bob, "rooms": rooms}


def names(entries):
    return [e["classroom"]["name"] for e in entries]


def history(db):
    return list(db.scalars(select(AllocationHistory).order_by(AllocationHistory.id)))


def test_recommendation_ranking_and_faculty_filter(api, db, world):
    lec = F.lecture(db, world["ada"].id, world["eng"].id, students=30)
    r = api.get(f"/api/allocations/recommendations/{lec.id}").json()
    # Own faculty first (smallest first), then shared (smallest first). No Business or inactive rooms.
    assert names(r["suitable"]) == ["E-35", "E-60", "S-32", "S-100"]
    assert r["undersized"] == [] and r["with_conflict"] == []
    assert r["suitable"][0]["is_own_faculty"] and r["suitable"][0]["spare_seats"] == 5


def test_no_room_large_enough_shows_largest_first(api, db, world):
    lec = F.lecture(db, world["ada"].id, world["eng"].id, students=150)
    r = api.get(f"/api/allocations/recommendations/{lec.id}").json()
    assert r["suitable"] == []
    assert names(r["undersized"]) == ["S-100", "E-60", "E-35", "S-32"]
    assert r["undersized"][0]["shortfall"] == 50


def test_busy_rooms_in_separate_section(api, db, world):
    other = F.lecture(db, world["bob"].id, world["eng"].id, subject="Chemistry", start="09:30", end="10:30")
    F.allocate(db, other.id, world["rooms"]["E-35"].id)
    lec = F.lecture(db, world["ada"].id, world["eng"].id, students=30)
    r = api.get(f"/api/allocations/recommendations/{lec.id}").json()
    assert "E-35" not in names(r["suitable"])
    assert names(r["with_conflict"]) == ["E-35"]
    c = r["with_conflict"][0]["conflicts"][0]
    assert c["subject_name"] == "Chemistry" and c["overlap"] == "09:30–10:00"


def test_back_to_back_is_not_a_conflict(api, db, world):
    other = F.lecture(db, world["bob"].id, world["eng"].id, start="10:00", end="11:00")
    F.allocate(db, other.id, world["rooms"]["E-35"].id)
    lec = F.lecture(db, world["ada"].id, world["eng"].id)
    r = api.get(f"/api/allocations/recommendations/{lec.id}").json()
    assert names(r["suitable"])[0] == "E-35"


def test_allocate_and_cancel_flow(api, db, world):
    lec = F.lecture(db, world["ada"].id, world["eng"].id)
    room = world["rooms"]["E-35"]
    r = api.post("/api/allocations", json={"lecture_id": lec.id, "classroom_id": room.id})
    assert r.status_code == 200
    assert r.json()["status"] == "assigned" and r.json()["classroom"]["name"] == "E-35"
    assert api.get("/api/lectures", params={"status": "unassigned"}).json() == []

    r = api.delete(f"/api/allocations/{lec.id}")
    assert r.status_code == 200 and r.json()["status"] == "unassigned"
    assert len(api.get("/api/lectures", params={"status": "unassigned"}).json()) == 1
    assert [h.action_type for h in history(db)] == ["ALLOCATE", "CANCEL"]
    assert api.delete(f"/api/allocations/{lec.id}").status_code == 409


def test_change_classroom_logs_previous(api, db, world):
    lec = F.lecture(db, world["ada"].id, world["eng"].id)
    rooms = world["rooms"]
    api.post("/api/allocations", json={"lecture_id": lec.id, "classroom_id": rooms["E-35"].id})
    r = api.post("/api/allocations", json={"lecture_id": lec.id, "classroom_id": rooms["S-100"].id})
    assert r.json()["classroom"]["name"] == "S-100"
    h = history(db)
    assert h[-1].action_type == "CHANGE"
    assert h[-1].previous_classroom_id == rooms["E-35"].id and h[-1].new_classroom_id == rooms["S-100"].id
    db.expire_all()
    assert len(list(db.scalars(select(Allocation).where(Allocation.status == "active")))) == 1
    same = api.post("/api/allocations", json={"lecture_id": lec.id, "classroom_id": rooms["S-100"].id})
    assert same.status_code == 409


def test_faculty_mismatch_is_hard_block(api, db, world):
    lec = F.lecture(db, world["ada"].id, world["eng"].id, students=10)
    r = api.post("/api/allocations", json={
        "lecture_id": lec.id, "classroom_id": world["rooms"]["B-30"].id,
        "acknowledge_capacity": True, "confirm_conflict": True,
    })
    assert r.status_code == 422 and r.json()["detail"]["code"] == "faculty_mismatch"


def test_inactive_room_rejected(api, db, world):
    lec = F.lecture(db, world["ada"].id, world["eng"].id)
    r = api.post("/api/allocations", json={"lecture_id": lec.id, "classroom_id": world["rooms"]["S-off"].id})
    assert r.status_code == 422


def test_capacity_warning_needs_acknowledgement(api, db, world):
    lec = F.lecture(db, world["ada"].id, world["eng"].id, students=40)
    body = {"lecture_id": lec.id, "classroom_id": world["rooms"]["E-35"].id}
    r = api.post("/api/allocations", json=body)
    assert r.status_code == 409
    w = r.json()["detail"]["warnings"]
    assert w[0]["type"] == "capacity" and w[0]["shortfall"] == 5
    r = api.post("/api/allocations", json={**body, "acknowledge_capacity": True})
    assert r.status_code == 200
    assert history(db)[0].capacity_acknowledged is True


def test_classroom_conflict_override_recorded(api, db, world):
    room = world["rooms"]["E-60"]
    other = F.lecture(db, world["bob"].id, world["eng"].id, start="09:30", end="10:30")
    F.allocate(db, other.id, room.id)
    lec = F.lecture(db, world["ada"].id, world["eng"].id)
    body = {"lecture_id": lec.id, "classroom_id": room.id}
    r = api.post("/api/allocations", json=body)
    assert r.status_code == 409
    assert r.json()["detail"]["warnings"][0]["type"] == "classroom_conflict"
    # Acknowledging only capacity is not enough
    assert api.post("/api/allocations", json={**body, "acknowledge_capacity": True}).status_code == 409
    r = api.post("/api/allocations", json={**body, "confirm_conflict": True})
    assert r.status_code == 200
    h = history(db)[0]
    assert h.conflict_override is True and h.action_type == "ALLOCATE"
    db.expire_all()
    a = db.scalar(select(Allocation).where(Allocation.lecture_id == lec.id))
    assert a.conflict_override_confirmed is True


def test_both_warnings_returned_together(api, db, world):
    room = world["rooms"]["E-35"]
    other = F.lecture(db, world["bob"].id, world["eng"].id)
    F.allocate(db, other.id, room.id)
    lec = F.lecture(db, world["ada"].id, world["eng"].id, students=50)
    r = api.post("/api/allocations", json={"lecture_id": lec.id, "classroom_id": room.id})
    assert {w["type"] for w in r.json()["detail"]["warnings"]} == {"capacity", "classroom_conflict"}


def test_recommendation_performance_at_target_scale(api, db, world):
    """SRS 11.2: under 1 s with 300 rooms and 5,000 lectures."""
    eng = world["eng"]
    db.execute(insert(Classroom), [
        {"name": f"R-{i}", "capacity": 20 + i % 200, "faculty_id": eng.id if i % 2 else None} for i in range(300)
    ])
    db.execute(insert(Teacher), [{"name": f"T-{i}"} for i in range(500)])
    tids = list(db.scalars(select(Teacher.id).where(Teacher.name.like("T-%"))))
    days = ["MON", "TUE", "WED", "THU", "FRI"]
    rows = []
    for i in range(5000):
        start_h = 9 + (i // 500) % 8
        rows.append({
            "subject_name": f"L-{i}", "teacher_id": tids[i % 500], "faculty_id": eng.id, "student_count": 25,
            "day": days[i % 5], "start_time": F.t(f"{start_h:02d}:00"), "end_time": F.t(f"{start_h:02d}:50"),
        })
    db.execute(insert(Lecture), rows)
    db.commit()
    room_ids = list(db.scalars(select(Classroom.id).where(Classroom.name.like("R-%"))))
    lec_ids = list(db.scalars(select(Lecture.id).where(Lecture.subject_name.like("L-%"))))
    db.execute(insert(Allocation), [
        {"lecture_id": lid, "classroom_id": room_ids[i % 300]} for i, lid in enumerate(lec_ids[:4000])
    ])
    db.commit()

    target = lec_ids[4500]
    api.get(f"/api/allocations/recommendations/{target}")  # warm-up
    t0 = clock.perf_counter()
    r = api.get(f"/api/allocations/recommendations/{target}")
    elapsed = clock.perf_counter() - t0
    assert r.status_code == 200
    assert elapsed < 1.0, f"recommendations took {elapsed:.2f}s"
