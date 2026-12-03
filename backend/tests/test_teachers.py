from tests import factories as F


def test_crud(api):
    tid = api.post("/api/teachers", json={"name": "Dr. Ada"}).json()["id"]
    assert api.patch(f"/api/teachers/{tid}", json={"name": "Dr. Ada L."}).json()["name"] == "Dr. Ada L."
    assert api.patch(f"/api/teachers/{tid}", json={"is_active": False}).json()["is_active"] is False
    assert api.get("/api/teachers", params={"include_inactive": False}).json() == []
    assert api.delete(f"/api/teachers/{tid}").status_code == 204
    assert api.get(f"/api/teachers/{tid}").status_code == 404


def test_same_name_allowed(api):
    assert api.post("/api/teachers", json={"name": "Ali"}).status_code == 201
    assert api.post("/api/teachers", json={"name": "Ali"}).status_code == 201


def test_deactivate_blocked_while_allocated(api, db):
    f = F.faculty(db)
    c = F.classroom(db)
    tch = F.teacher(db)
    lec = F.lecture(db, tch.id, f.id)
    F.allocate(db, lec.id, c.id)
    r = api.patch(f"/api/teachers/{tch.id}", json={"is_active": False})
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "has_active_allocations"


def test_delete_blocked_with_lectures(api, db):
    f = F.faculty(db)
    tch = F.teacher(db)
    F.lecture(db, tch.id, f.id)
    assert api.delete(f"/api/teachers/{tch.id}").status_code == 409
