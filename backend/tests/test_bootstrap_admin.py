from sqlalchemy import select

from app.bootstrap_admin import bootstrap
from app.models import Administrator


def test_skips_without_env(monkeypatch, db):
    monkeypatch.delenv("ADMIN_USERNAME", raising=False)
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    assert bootstrap().startswith("skipped")
    assert db.scalars(select(Administrator)).all() == []


def test_rejects_short_password(monkeypatch, db):
    monkeypatch.setenv("ADMIN_USERNAME", "registrar")
    monkeypatch.setenv("ADMIN_PASSWORD", "short")
    assert bootstrap().startswith("NOT created")
    assert db.scalars(select(Administrator)).all() == []


def test_creates_then_never_overwrites(monkeypatch, client, db):
    monkeypatch.setenv("ADMIN_USERNAME", "registrar")
    monkeypatch.setenv("ADMIN_PASSWORD", "first-password-123")
    assert bootstrap() == "created: administrator 'registrar'"
    ok = client.post("/api/auth/login", data={"username": "registrar", "password": "first-password-123"})
    assert ok.status_code == 200

    monkeypatch.setenv("ADMIN_PASSWORD", "second-password-456")
    assert bootstrap().startswith("exists")
    again = client.post("/api/auth/login", data={"username": "registrar", "password": "first-password-123"})
    assert again.status_code == 200
    assert len(db.scalars(select(Administrator)).all()) == 1
