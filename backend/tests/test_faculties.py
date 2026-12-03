from tests import factories as F


def test_requires_login(client):
    assert client.get("/api/faculties").status_code == 401


def test_create_list_get(api):
    r = api.post("/api/faculties", json={"name": "  Engineering  "})
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "Engineering"  # trimmed
    assert body["is_active"] is True
    assert api.get(f"/api/faculties/{body['id']}").json()["name"] == "Engineering"
    assert [f["name"] for f in api.get("/api/faculties").json()] == ["Engineering"]


def test_duplicate_name_case_insensitive(api):
    api.post("/api/faculties", json={"name": "Business"})
    r = api.post("/api/faculties", json={"name": "business"})
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "duplicate_name"


def test_empty_name_rejected(api):
    assert api.post("/api/faculties", json={"name": "   "}).status_code == 422


def test_rename_and_deactivate(api):
    fid = api.post("/api/faculties", json={"name": "Eng"}).json()["id"]
    r = api.patch(f"/api/faculties/{fid}", json={"name": "Engineering", "is_active": False})
    assert r.status_code == 200
    assert r.json() == {**r.json(), "name": "Engineering", "is_active": False}
    active_only = api.get("/api/faculties", params={"include_inactive": False}).json()
    assert active_only == []


def test_deactivate_blocked_while_allocated(api, db):
    f = F.faculty(db)
    c = F.classroom(db, faculty_id=f.id)
    tch = F.teacher(db)
    lec = F.lecture(db, tch.id, f.id)
    F.allocate(db, lec.id, c.id)
    r = api.patch(f"/api/faculties/{f.id}", json={"is_active": False})
    assert r.status_code == 409
    detail = r.json()["detail"]
    assert detail["code"] == "has_active_allocations"
    assert detail["affected"][0]["lecture_id"] == lec.id


def test_delete_soft_and_blocked_when_in_use(api, db):
    f = F.faculty(db)
    F.classroom(db, faculty_id=f.id)
    assert api.delete(f"/api/faculties/{f.id}").status_code == 409

    empty = F.faculty(db, name="Arts")
    assert api.delete(f"/api/faculties/{empty.id}").status_code == 204
    assert api.get(f"/api/faculties/{empty.id}").status_code == 404
    # Row still exists (soft delete), and the name can be reused
    db.refresh(empty)
    assert empty.deleted_at is not None
    assert api.post("/api/faculties", json={"name": "Arts"}).status_code == 201


def test_faculty_classrooms_and_count(api, db):
    f = F.faculty(db)
    F.classroom(db, name="E-2", faculty_id=f.id)
    F.classroom(db, name="E-1", faculty_id=f.id)
    F.classroom(db, name="Shared-1")
    rooms = api.get(f"/api/faculties/{f.id}/classrooms").json()
    assert [r["name"] for r in rooms] == ["E-1", "E-2"]
    assert api.get(f"/api/faculties/{f.id}").json()["classroom_count"] == 2
