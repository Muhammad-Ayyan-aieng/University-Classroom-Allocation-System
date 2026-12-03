import pytest

from tests import factories as F


@pytest.fixture
def data(db):
    eng = F.faculty(db, "Engineering")
    biz = F.faculty(db, "Business")
    ada = F.teacher(db, "Ada")
    bob = F.teacher(db, "Bob")
    e1 = F.classroom(db, "E-1", 30, eng.id)
    s1 = F.classroom(db, "S-1", 100)
    F.classroom(db, "Idle", 50)
    # Engineering: one in own room (over capacity), one in shared room; one unassigned
    l1 = F.lecture(db, ada.id, eng.id, subject="Maths", students=40, day="MON", start="09:00", end="10:00")
    l2 = F.lecture(db, ada.id, eng.id, subject="Physics", students=20, day="MON", start="10:00", end="11:30")
    F.lecture(db, ada.id, eng.id, subject="Unplaced", day="TUE")
    # Business lecture double-booked with Physics in S-1 (overlap 10:30–11:30)
    l4 = F.lecture(db, bob.id, biz.id, subject="Finance", students=50, day="MON", start="10:30", end="12:00")
    F.allocate(db, l1.id, e1.id)
    F.allocate(db, l2.id, s1.id)
    F.allocate(db, l4.id, s1.id)
    return {"eng": eng, "biz": biz, "ada": ada, "e1": e1, "s1": s1}


def test_dashboard(api, data):
    d = api.get("/api/dashboard").json()
    t = d["totals"]
    assert (t["faculties"], t["classrooms"], t["shared_classrooms"], t["teachers"]) == (2, 3, 2, 2)
    assert (t["lectures"], t["assigned"], t["unassigned"]) == (4, 3, 1)
    # Booked: E-1 60 min; S-1 10:00–12:00 merged = 120 min; Idle 0. Available 3 * 2725.
    assert t["utilization_pct"] == round(100 * 180 / (3 * 2725), 1)
    mon = d["availability"][0]
    assert mon["day"] == "MON" and mon["lectures"] == 3 and mon["unused_classrooms"] == 1
    assert [f["faculty"] for f in d["faculties"]] == ["Business", "Engineering"]
    assert d["recent_activity"] == []


def test_faculty_allocation_report(api, data):
    rows = {r["faculty"]: r for r in api.get("/api/reports/faculty-allocation").json()}
    eng = rows["Engineering"]
    assert (eng["lectures"], eng["assigned"], eng["unassigned"]) == (3, 2, 1)
    assert (eng["in_own_classrooms"], eng["in_shared_classrooms"], eng["own_classrooms"]) == (1, 1, 1)


def test_utilization_report(api, data):
    r = api.get("/api/reports/classroom-utilization").json()
    rows = {x["classroom"]: x for x in r["rows"]}
    assert rows["S-1"]["booked_minutes"] == 120 and rows["S-1"]["lectures"] == 2
    assert rows["E-1"]["avg_seat_occupancy_pct"] == round(100 * 40 / 30, 1)
    assert rows["Idle"]["utilization_pct"] == 0
    mon = api.get("/api/reports/classroom-utilization", params={"day": "MON"}).json()
    assert {x["classroom"]: x for x in mon["rows"]}["S-1"]["utilization_pct"] == round(100 * 120 / 545, 1)


def test_capacity_mismatch_report(api, data):
    rows = api.get("/api/reports/capacity-mismatch").json()
    assert [(r["subject_name"], r["shortfall"]) for r in rows] == [("Maths", 10)]


def test_conflict_report(api, data):
    rows = api.get("/api/reports/classroom-conflicts").json()
    assert len(rows) == 1
    assert rows[0]["classroom"] == "S-1" and rows[0]["overlap"] == "10:30–11:30"
    assert {rows[0]["first"]["subject_name"], rows[0]["second"]["subject_name"]} == {"Physics", "Finance"}
    assert api.get("/api/reports/classroom-conflicts", params={"day": "TUE"}).json() == []


def test_weekly_and_status_reports_with_filters(api, data):
    all_rows = api.get("/api/reports/weekly-allocation").json()
    assert len(all_rows) == 4
    assert len(api.get("/api/reports/weekly-allocation", params={"classroom_id": data["s1"].id}).json()) == 2
    assert len(api.get("/api/reports/weekly-allocation", params={"faculty_id": data["eng"].id, "day": "MON"}).json()) == 2
    s = api.get("/api/reports/assignment-status", params={"status": "unassigned"}).json()
    assert (s["assigned"], s["unassigned"], len(s["rows"])) == (3, 1, 1)
    sched = api.get("/api/reports/teacher-schedule", params={"teacher_id": data["ada"].id}).json()
    assert [r["subject_name"] for r in sched] == ["Maths", "Physics", "Unplaced"]
