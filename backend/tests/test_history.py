from tests import factories as F


def test_history_records_full_lifecycle(api, db):
    eng = F.faculty(db)
    ada = F.teacher(db)
    a = F.classroom(db, "A", 40)
    b = F.classroom(db, "B", 40)
    lec = F.lecture(db, ada.id, eng.id)

    api.post("/api/allocations", json={"lecture_id": lec.id, "classroom_id": a.id})
    api.post("/api/allocations", json={"lecture_id": lec.id, "classroom_id": b.id})
    api.delete(f"/api/allocations/{lec.id}")

    page = api.get("/api/history").json()
    assert page["total"] == 3
    items = page["items"]  # newest first
    assert [i["action_type"] for i in items] == ["CANCEL", "CHANGE", "ALLOCATE"]
    assert items[1]["previous_classroom"] == "A" and items[1]["new_classroom"] == "B"
    assert items[0]["previous_classroom"] == "B" and items[0]["new_classroom"] is None
    assert items[0]["administrator"] == "admin"
    assert items[0]["lecture"] == "Mathematics" and items[0]["time"] == "09:00–10:00"


def test_history_filters_and_paging(api, db):
    eng = F.faculty(db)
    ada = F.teacher(db)
    bob = F.teacher(db, "Bob")
    room = F.classroom(db, "A", 40)
    l1 = F.lecture(db, ada.id, eng.id)
    l2 = F.lecture(db, bob.id, eng.id, subject="Physics")
    api.post("/api/allocations", json={"lecture_id": l1.id, "classroom_id": room.id})
    api.post("/api/allocations", json={"lecture_id": l2.id, "classroom_id": room.id, "confirm_conflict": True})

    assert api.get("/api/history", params={"lecture_id": l1.id}).json()["total"] == 1
    assert api.get("/api/history", params={"overrides_only": True}).json()["items"][0]["lecture"] == "Physics"
    assert api.get("/api/history", params={"classroom_id": room.id}).json()["total"] == 2
    assert api.get("/api/history", params={"action_type": "CANCEL"}).json()["total"] == 0
    page = api.get("/api/history", params={"limit": 1, "offset": 1}).json()
    assert page["total"] == 2 and len(page["items"]) == 1 and page["items"][0]["lecture"] == "Mathematics"


def test_history_is_read_only(api):
    assert api.delete("/api/history").status_code == 405
    assert api.post("/api/history", json={}).status_code == 405
