"""Create the first administrator from environment variables when the app starts (hosted setup).

    ADMIN_USERNAME   the login name
    ADMIN_PASSWORD   at least 10 characters

Runs on every start but only CREATES the account if that username does not exist yet.
It never changes an existing account, so after the first successful login the
ADMIN_PASSWORD variable can (and should) be removed from the hosting dashboard.
To reset a forgotten password, use `python -m app.create_admin <username>`.
Never stops the app from starting: problems are printed to the log.
"""

import os

from sqlalchemy import select

from app.create_admin import MIN_PASSWORD_LENGTH
from app.db import SessionLocal
from app.models import Administrator
from app.security import hash_password


def bootstrap() -> str:
    username = os.environ.get("ADMIN_USERNAME", "").strip()
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not username or not password:
        return "skipped: ADMIN_USERNAME / ADMIN_PASSWORD not set"
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"NOT created: ADMIN_PASSWORD must be at least {MIN_PASSWORD_LENGTH} characters"
    with SessionLocal() as db:
        if db.scalar(select(Administrator).where(Administrator.username == username)):
            return f"exists: '{username}' left unchanged (remove ADMIN_PASSWORD from the environment)"
        db.add(Administrator(username=username, password_hash=hash_password(password)))
        db.commit()
    return f"created: administrator '{username}'"


if __name__ == "__main__":
    try:
        print("admin bootstrap:", bootstrap())
    except Exception as exc:  # never block startup
        print("admin bootstrap failed:", type(exc).__name__, exc)
