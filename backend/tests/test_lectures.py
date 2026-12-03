import pytest
from sqlalchemy import select

from app.models import Allocation, AllocationHistory
from tests import factories as F


@pytest.fixture
def base(db):
    eng = F.faculty(db, "Engineering")
    ada = F.teacher(db, "Dr. Ada")
    return eng, ada


def payload(fac, tch, **kw):
    p = {"subject_name": "Mathematics", "teacher_id": tch.id, "faculty_id": fac.id,
         "student_count": 30, "day": "MON", "start_time": "09:00", "end_time": "10:00"}
    p.update(kw)
    return p


def test_create_and_read(api, base):
    eng, ada = base
    r = api.post("/api/lectures", json=payload(eng, ada, start_time="09:10", end_time="10:40"))
    assert r.status_code == 201, r.text
    lec = r.json()
    assert lec["status"] == "unassigned" and lec["classroom"] is None
    assert lec["start_time"] == "09:10" and lec["end_time"] == "10:40"
    assert lec["teacher"]["name"] == "Dr. Ada" and lec["faculty"]["name"] == "Engineering"


@pytest.mark.parametrize(
    ("start", "end", "code"),
    [("10:00", "10:00", "invalid_time_range"), ("10:00", "09:00", "invalid_time_range"),
     ("08:00", "09:00", "outside_teaching_hours"), ("17:00", "18:00", "outside_teaching_hours")],
)
def test_time_validation(api, base, start, end, code):
    eng, ada = base
    r = api.post("/api/lectures", json=payload(eng, ada, start_time=start, end_time=end))
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == code


def test_bad_day_and_seconds_rejected(api, base):
    eng, ada = base
    assert api.post("/api/lectures", json=payload(eng, ada, day="SAT")).status_code == 422
    assert api.post("/api/lectures", json=payload(eng, ada, start_time="09:00:30")).status_code == 422


def test_teacher_clash_blocked_on_create(api, base):
    eng, ada = base
    api.post("/api/lectures", json=payload(eng, ada))
    r = api.post("/api/lectures", json=payload(eng, ada, subject_name="Physics", start_time="09:30", end_time="10:30"))
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "teacher_conflict"
    assert r.json()["detail"]["conflicts"][0]["subject_name"] == "Mathematics"


def test_back_to_back_and_other_day_allowed(api, base):
    eng, ada = base
    api.post("/api/lectures", json=payload(eng, ada))
    assert api.post("/api/lectures", json=payload(eng, ada, start_time="10:00", end_time="11:00")).status_code == 201
    assert api.post("/api/lectures", json=payload(eng, ada, day="TUE")).status_code == 201


def test_teacher_clash_blocked_on_edit(api, base):
    eng, ada = base
    api.post("/api/lectures", json=payload(eng, ada))
    lid = api.post("/api/lectures", json=payload(eng, ada, start_time="11:00", end_time="12:00")).json()["id"]
    r = api.patch(f"/api/lectures/{lid}", json={"start_time": "09:45"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "teacher_conflict"
    # Editing a lecture does not clash with itself
    assert api.patch(f"/api/lectures/{lid}", json={"end_time": "12:30"}).status_code == 200


def test_inactive_teacher_rejected(api, db, base):
    eng, _ = base
    old = F.teacher(db, "Old", is_active=False)
    r = api.post("/api/lectures", json=payload(eng, old))
    assert r.status_code == 422 and r.json()["detail"]["code"] == "inactive_teacher"


def test_list_filters_and_order(api, db, base):
    eng, ada = base
    bob = F.teacher(db, "Bob")
    api.post("/api/lectures", json=payload(eng, ada, day="TUE"))
    api.post("/api/lectures", json=payload(eng, bob, subject_name="Late", start_time="14:00", end_time="15:00"))
    api.post("/api/lectures", json=payload(eng, ada, subject_name="Early", start_time="08:30", end_time="09:00"))
    subjects = [x["subject_name"] for x in api.get("/api/lectures").json()]
    assert subjects == ["Early", "Late", "Mathematics"]
    assert len(api.get("/api/lectures", params={"teacher_id": bob.id}).json()) == 1
    assert len(api.get("/api/lectures", params={"day": "TUE"}).json()) == 1
    assert len(api.get("/api/lectures", params={"status": "assigned"}).json()) == 0


# ---------- D2: editing an assigned lecture ----------

@pytest.fixture
def assigned(db, base):
    eng, ada = base
    room = F.classroom(db, "E-101", capacity=40, faculty_id=eng.id)
    lec = F.lecture(db, ada.id, eng.id, students=30)
    F.allocate(db, lec.id, room.id)
    return lec, room


def _history(db):
    return list(db.scalars(select(AllocationHistory).order_by(AllocationHistory.id)))


def test_edit_assigned_still_valid_keeps_room(api, db, assigned):
    lec, room = assigned
    r = api.patch(f"/api/lectures/{lec.id}", json={"start_time": "09:15", "student_count": 40})
    assert r.status_code == 200
    assert r.json()["status"] == "assigned" and r.json()["classroom"]["id"] == room.id
    assert _history(db) == []


def test_edit_assigned_capacity_warning_requires_decision(api, db, assigned):
    lec, room = assigned
    r = api.patch(f"/api/lectures/{lec.id}", json={"student_count": 50})
    assert r.status_code == 409
    d = r.json()["detail"]
    assert d["code"] == "confirmation_required"
    assert d["warnings"][0]["type"] == "capacity" and d["warnings"][0]["shortfall"] == 10
    assert d["allowed_actions"] == ["keep", "unassign"]
    db.expire_all()
    assert api.get(f"/api/lectures/{lec.id}").json()["student_count"] == 30  # nothing saved

    r = api.patch(f"/api/lectures/{lec.id}", json={"student_count": 50, "on_warning": "keep"})
    assert r.status_code == 200 and r.json()["classroom"]["id"] == room.id
    h = _history(db)
    assert [x.action_type for x in h] == ["REVALIDATE_KEEP"] and h[0].capacity_acknowledged


def test_edit_assigned_unassign(api, db, assigned):
    lec, _ = assigned
    r = api.patch(f"/api/lectures/{lec.id}", json={"student_count": 50, "on_warning": "unassign"})
    assert r.status_code == 200 and r.json()["status"] == "unassigned"
    assert [x.action_type for x in _history(db)] == ["CANCEL"]


def test_edit_assigned_room_conflict_warning(api, db, base, assigned):
    lec, room = assigned
    eng, _ = base
    bob = F.teacher(db, "Bob")
    other = F.lecture(db, bob.id, eng.id, subject="Chemistry", start="11:00", end="12:00")
    F.allocate(db, other.id, room.id)
    r = api.patch(f"/api/lectures/{lec.id}", json={"start_time": "10:30", "end_time": "11:30"})
    assert r.status_code == 409
    w = r.json()["detail"]["warnings"]
    assert w[0]["type"] == "classroom_conflict"
    assert w[0]["conflicts"][0]["subject_name"] == "Chemistry"
    assert w[0]["conflicts"][0]["overlap"] == "11:00–11:30"


def test_edit_assigned_faculty_change_must_unassign(api, db, assigned):
    lec, _ = assigned
    biz = F.faculty(db, "Business")
    r = api.patch(f"/api/lectures/{lec.id}", json={"faculty_id": biz.id})
    assert r.status_code == 409 and r.json()["detail"]["allowed_actions"] == ["unassign"]
    r = api.patch(f"/api/lectures/{lec.id}", json={"faculty_id": biz.id, "on_warning": "keep"})
    assert r.status_code == 422
    r = api.patch(f"/api/lectures/{lec.id}", json={"faculty_id": biz.id, "on_warning": "unassign"})
    assert r.status_code == 200 and r.json()["status"] == "unassigned"


def test_delete_assigned_cancels_and_logs(api, db, assigned):
    lec, _ = assigned
    assert api.delete(f"/api/lectures/{lec.id}").status_code == 204
    assert api.get(f"/api/lectures/{lec.id}").status_code == 404
    db.expire_all()
    assert db.scalar(select(Allocation)).status == "cancelled"
    assert [x.action_type for x in _history(db)] == ["CANCEL"]
