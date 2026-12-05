from tests import factories as F


def _setup(db):
    eng = F.faculty(db, "Engineering")
    biz = F.faculty(db, "Business")
    ada = F.teacher(db, "Dr. Ada")
    rooms = {
        "E-40": F.classroom(db, "E-40", 40, eng.id),
        "B-30": F.classroom(db, "B-30", 30, biz.id),
        "S-80": F.classroom(db, "S-80", 80),
        "S-off": F.classroom(db, "S-off", 50, is_active=False),
    }
    maths = F.lecture(db, ada.id, eng.id, "Maths", day="MON", start="09:00", end="10:30")
    late = F.lecture(db, ada.id, eng.id, "Physics", day="MON", start="13:00", end="14:00")
    other_day = F.lecture(db, ada.id, eng.id, "Chemistry", day="TUE", start="09:00", end="10:30")
    F.allocate(db, maths.id, rooms["E-40"].id)
    F.allocate(db, late.id, rooms["S-80"].id)
    F.allocate(db, other_day.id, rooms["B-30"].id)
    return {"eng": eng, "rooms": rooms}


def _names(rooms):
    return [r["name"] for r in rooms]


def test_free_and_busy_rooms_at_a_time(api, db):
    _setup(db)
    r = api.get("/api/availability/free-rooms", params={"day": "MON", "start": "10:00", "end": "11:00"})
    assert r.status_code == 200, r.text
    body = r.json()
    # Smallest first; inactive room never listed; the Tuesday booking of B-30 does not count.
    assert _names(body["free"]) == ["B-30", "S-80"]
    assert _names(body["busy"]) == ["E-40"]
    assert body["busy"][0]["bookings"][0]["subject_name"] == "Maths"
    s80 = body["free"][1]
    assert (s80["free_from"], s80["free_until"]) == ("08:30", "13:00")
    b30 = body["free"][0]
    assert (b30["free_from"], b30["free_until"]) == ("08:30", "17:35")


def test_touching_times_count_as_free(api, db):
    _setup(db)
    body = api.get("/api/availability/free-rooms", params={"day": "MON", "start": "10:30", "end": "13:00"}).json()
    assert "E-40" in _names(body["free"]) and "S-80" in _names(body["free"])
    e40 = next(r for r in body["free"] if r["name"] == "E-40")
    assert (e40["free_from"], e40["free_until"]) == ("10:30", "17:35")


def test_faculty_and_capacity_filters(api, db):
    w = _setup(db)
    body = api.get("/api/availability/free-rooms",
                   params={"day": "WED", "start": "09:00", "end": "10:00", "faculty_id": w["eng"].id}).json()
    assert _names(body["free"]) == ["E-40", "S-80"]  # Business room excluded
    body = api.get("/api/availability/free-rooms",
                   params={"day": "WED", "start": "09:00", "end": "10:00", "min_capacity": 50}).json()
    assert _names(body["free"]) == ["S-80"]


def test_cancelled_allocation_frees_the_room(api, db):
    _setup(db)
    lec = api.get("/api/lectures").json()
    maths = next(x for x in lec if x["subject_name"] == "Maths")
    assert api.delete(f"/api/allocations/{maths['id']}").status_code in (200, 204)
    body = api.get("/api/availability/free-rooms", params={"day": "MON", "start": "09:00", "end": "10:00"}).json()
    assert "E-40" in _names(body["free"])


def test_validation(api):
    bad = [
        {"day": "MON", "start": "11:00", "end": "10:00"},
        {"day": "MON", "start": "08:00", "end": "09:00"},
        {"day": "SAT", "start": "09:00", "end": "10:00"},
    ]
    for params in bad:
        assert api.get("/api/availability/free-rooms", params=params).status_code == 422


def test_needs_login(client):
    assert client.get("/api/availability/free-rooms",
                      params={"day": "MON", "start": "09:00", "end": "10:00"}).status_code == 401
