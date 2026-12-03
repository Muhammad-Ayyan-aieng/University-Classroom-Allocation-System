import pytest

from tests import factories as F


@pytest.fixture
def setup(db):
    eng = F.faculty(db, "Engineering")
    biz = F.faculty(db, "Business")
    ada = F.teacher(db, "Dr. Ada")
    room = F.classroom(db, "Hall", 100)
    l1 = F.lecture(db, ada.id, eng.id, subject="Maths", day="MON", start="09:00", end="10:00")
    l2 = F.lecture(db, ada.id, biz.id, subject="Finance", day="MON", start="13:00", end="14:30")
    F.lecture(db, ada.id, eng.id, subject="Physics", day="WED", start="11:00", end="12:00")  # unassigned
    F.allocate(db, l1.id, room.id)
    F.allocate(db, l2.id, room.id)
    return eng, ada, room


def test_teacher_view(api, setup):
    _, ada, _ = setup
    tt = api.get(f"/api/timetables/teacher/{ada.id}").json()
    assert tt["title"] == "Dr. Ada"
    assert [d["day"] for d in tt["days"]] == ["MON", "TUE", "WED", "THU", "FRI"]
    assert [x["subject_name"] for x in tt["days"][0]["lectures"]] == ["Maths", "Finance"]
    assert (tt["total"], tt["assigned"], tt["unassigned"]) == (3, 2, 1)
    assert tt["days"][0]["free_slots"] is None


def test_faculty_view(api, setup):
    eng, _, _ = setup
    tt = api.get(f"/api/timetables/faculty/{eng.id}").json()
    assert tt["total"] == 2
    assert tt["days"][2]["lectures"][0]["status"] == "unassigned"


def test_classroom_view_free_slots(api, setup):
    _, _, room = setup
    tt = api.get(f"/api/timetables/classroom/{room.id}").json()
    assert tt["subtitle"] == "Classroom timetable · Shared · 100 seats"
    mon = tt["days"][0]
    assert mon["free_slots"] == [
        {"start": "08:30", "end": "09:00"},
        {"start": "10:00", "end": "13:00"},
        {"start": "14:30", "end": "17:35"},
    ]
    assert mon["booked_minutes"] == 150
    assert tt["days"][1]["free_slots"] == [{"start": "08:30", "end": "17:35"}]


def test_unknown_view_and_missing_id(api, setup):
    assert api.get("/api/timetables/room/1").status_code == 422
    assert api.get("/api/timetables/teacher/999").status_code == 404
