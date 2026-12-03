from sqlalchemy import select

from app.models import Allocation, AllocationHistory
from tests import factories as F


def _term(db):
    eng = F.faculty(db, "Engineering")
    ada = F.teacher(db, "Dr. Ada")
    r1 = F.classroom(db, "E-101", 40, eng.id)
    r2 = F.classroom(db, "S-200", 80)
    l1 = F.lecture(db, ada.id, eng.id, "Maths", day="MON")
    l2 = F.lecture(db, ada.id, eng.id, "Physics", day="TUE")
    l3 = F.lecture(db, ada.id, eng.id, "Chemistry", day="WED")
    F.allocate(db, l1.id, r1.id)
    F.allocate(db, l2.id, r2.id)
    return {"eng": eng, "ada": ada, "rooms": [r1, r2], "lectures": [l1, l2, l3]}


def _close(api, lectures="keep", confirm="CLOSE SEMESTER", label="Fall 2026"):
    return api.post("/api/semester/close", json={"label": label, "lectures": lectures, "confirm": confirm})


def test_summary(api, db):
    _term(db)
    assert api.get("/api/semester/summary").json() == {
        "lectures": 3, "assigned_lectures": 2, "occupied_classrooms": 2,
    }


def test_close_keep_frees_rooms_and_keeps_lectures(api, db):
    w = _term(db)
    r = _close(api)
    assert r.status_code == 200, r.text
    assert r.json() == {"freed_allocations": 2, "deleted_lectures": 0}

    assert db.scalars(select(Allocation).where(Allocation.status == "active")).all() == []
    lectures = api.get("/api/lectures").json()
    assert len(lectures) == 3 and all(lec["classroom"] is None for lec in lectures)

    rows = db.scalars(select(AllocationHistory)).all()
    assert len(rows) == 2
    assert {h.action_type for h in rows} == {"CANCEL"}
    assert {h.note for h in rows} == {"End of semester: Fall 2026"}

    # Rooms are free again: a kept lecture can be allocated next semester.
    lec = w["lectures"][0]
    ok = api.post("/api/allocations", json={"lecture_id": lec.id, "classroom_id": w["rooms"][0].id})
    assert ok.status_code in (200, 201), ok.text


def test_close_delete_removes_lectures_but_keeps_rooms_teachers_history(api, db):
    w = _term(db)
    r = _close(api, lectures="delete")
    assert r.json() == {"freed_allocations": 2, "deleted_lectures": 3}
    assert api.get("/api/lectures").json() == []
    assert len(api.get("/api/classrooms").json()) == 2
    assert len(api.get("/api/teachers").json()) == 1
    hist = api.get("/api/history").json()
    assert hist["total"] == 2
    assert {i["lecture"] for i in hist["items"]} == {"Maths", "Physics"}
    # Nothing blocks deactivating a room or teacher afterwards (D3).
    assert api.patch(f"/api/classrooms/{w['rooms'][0].id}", json={"is_active": False}).status_code == 200
    assert api.patch(f"/api/teachers/{w['ada'].id}", json={"is_active": False}).status_code == 200
    assert api.get("/api/semester/summary").json() == {
        "lectures": 0, "assigned_lectures": 0, "occupied_classrooms": 0,
    }


def test_close_requires_typed_confirmation(api, db):
    _term(db)
    r = _close(api, confirm="yes")
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "confirmation_text_mismatch"
    assert len(db.scalars(select(Allocation).where(Allocation.status == "active")).all()) == 2


def test_close_validates_input(api, db):
    assert _close(api, label="   ").status_code == 422
    assert _close(api, lectures="archive").status_code == 422


def test_close_on_empty_database(api):
    assert _close(api).json() == {"freed_allocations": 0, "deleted_lectures": 0}


def test_close_needs_login(client):
    r = client.post("/api/semester/close", json={"label": "x", "lectures": "keep", "confirm": "CLOSE SEMESTER"})
    assert r.status_code == 401
