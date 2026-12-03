import os

# Tests use a separate database in the same PostgreSQL server. Must be set before app imports.
TEST_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://ucas:change-me@localhost:5433/ucas_test"
)
os.environ["DATABASE_URL"] = TEST_URL

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402


def _ensure_database() -> None:
    url = make_url(TEST_URL)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": url.database}
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()


_ensure_database()

from app import models  # noqa: E402,F401
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def _clean_tables():
    yield
    names = ", ".join(t.name for t in reversed(Base.metadata.sorted_tables))
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


ADMIN_USER = "admin"
ADMIN_PASS = "correct-horse-battery"


@pytest.fixture
def admin(db):
    from app.models import Administrator
    from app.security import hash_password

    a = Administrator(username=ADMIN_USER, password_hash=hash_password(ADMIN_PASS))
    db.add(a)
    db.commit()
    return a


@pytest.fixture
def api(client, admin):
    """Test client already logged in as the administrator."""
    r = client.post("/api/auth/login", data={"username": ADMIN_USER, "password": ADMIN_PASS})
    assert r.status_code == 200, r.text
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return client
