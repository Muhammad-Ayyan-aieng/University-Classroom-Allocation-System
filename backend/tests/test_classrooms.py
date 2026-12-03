from tests import factories as F


def test_create_shared_and_faculty_rooms(api, db):
    f = F.faculty(db)
    shared = api.post("/api/classrooms", json={"name": "Hall A", "capacity": 120}).json()
    assert shared["is_shared"] is True and shared["faculty"] is None
    own = api.post("/api/classrooms", json={"name": "E-101", "capacity": 40, "faculty_id": f.id}).json()
    assert own["is_shared"] is False and own["faculty"]["name"] == "Engineering"


def test_validation(api, db):
    assert api.post("/api/classrooms", json={"name": "X", "capacity": 0}).status_code == 422
    assert api.post("/api/classrooms", json={"name": "X", "capacity": 10, "faculty_id": 999}).status_code == 404
    inactive = F.faculty(db, name="Old", is_active=False)
    r = api.post("/api/classrooms", json={"name": "X", "capacity": 10, "faculty_id": inactive.id})
    assert r.status_code == 422
    api.post("/api/classrooms", json={"name": "Lab", "capacity": 10})
    assert api.post("/api/classrooms", json={"name": "LAB", "capacity": 10}).status_code == 409


def test_list_filters(api, db):
    f = F.faculty(db)
    F.classroom(db, name="E-1", faculty_id=f.id)
    F.classroom(db, name="S-1")
    F.classroom(db, name="S-2", is_active=False)
    names = lambda **p: [c["name"] for c in api.get("/api/classrooms", params=p).json()]  # noqa: E731
    assert names() == ["E-1", "S-1", "S-2"]
    assert names(shared=True) == ["S-1", "S-2"]
    assert names(shared=False) == ["E-1"]
    assert names(faculty_id=f.id) == ["E-1"]
    assert names(include_inactive=False) == ["E-1", "S-1"]


def _allocated_room(db, students=30, capacity=40, room_faculty=True):
    f = F.faculty(db)
    c = F.classroom(db, capacity=capacity, faculty_id=f.id if room_faculty else None)
    tch = F.teacher(db)
    lec = F.lecture(db, tch.id, f.id, students=students)
    F.allocate(db, lec.id, c.id)
    return f, c, lec


def test_capacity_reduction_blocked_below_allocated_students(api, db):
    _, c, lec = _allocated_room(db, students=30, capacity=40)
    r = api.patch(f"/api/classrooms/{c.id}", json={"capacity": 25})
    assert r.status_code == 409
    assert r.json()["detail"]["affected"][0]["lecture_id"] == lec.id
    # Reducing but still big enough is fine
    assert api.patch(f"/api/classrooms/{c.id}", json={"capacity": 30}).json()["capacity"] == 30


def test_deactivate_and_delete_blocked_while_allocated(api, db):
    _, c, _ = _allocated_room(db)
    assert api.patch(f"/api/classrooms/{c.id}", json={"is_active": False}).status_code == 409
    assert api.delete(f"/api/classrooms/{c.id}").status_code == 409


def test_change_owner_blocked_if_other_faculty_lectures_allocated(api, db):
    _, c, _ = _allocated_room(db, room_faculty=False)  # shared room, Engineering lecture
    biz = F.faculty(db, name="Business")
    r = api.patch(f"/api/classrooms/{c.id}", json={"faculty_id": biz.id})
    assert r.status_code == 409


def test_make_shared_always_allowed(api, db):
    _, c, _ = _allocated_room(db)
    r = api.patch(f"/api/classrooms/{c.id}", json={"make_shared": True})
    assert r.status_code == 200 and r.json()["is_shared"] is True


def test_delete_unallocated_is_soft(api, db):
    c = F.classroom(db)
    assert api.delete(f"/api/classrooms/{c.id}").status_code == 204
    assert api.get(f"/api/classrooms/{c.id}").status_code == 404
    db.refresh(c)
    assert c.deleted_at is not None
