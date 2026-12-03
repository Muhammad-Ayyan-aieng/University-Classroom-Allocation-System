from tests.conftest import ADMIN_PASS, ADMIN_USER


def login(client, password=ADMIN_PASS, username=ADMIN_USER):
    return client.post("/api/auth/login", data={"username": username, "password": password})


def test_login_success_and_me(client, admin):
    r = login(client)
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == ADMIN_USER


def test_wrong_password_rejected(client, admin):
    assert login(client, password="nope").status_code == 401


def test_unknown_user_rejected(client, admin):
    assert login(client, username="ghost").status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401
    bad = client.get("/api/auth/me", headers={"Authorization": "Bearer garbage"})
    assert bad.status_code == 401


def test_lockout_after_five_failures(client, admin):
    for _ in range(5):
        assert login(client, password="wrong").status_code == 401
    # Even the correct password is refused while locked
    assert login(client).status_code == 429


def test_password_is_hashed(db, admin):
    assert admin.password_hash != ADMIN_PASS
    assert admin.password_hash.startswith("$argon2")
