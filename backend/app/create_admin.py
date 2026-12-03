"""Create or reset the administrator account during system setup (SRS 10.7).

Usage:
    python -m app.create_admin <username>
The password is asked interactively (never passed on the command line).
For scripted setup (e.g. Docker), set the UCAS_ADMIN_PASSWORD environment variable instead.
"""

import getpass
import os
import sys

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Administrator
from app.security import hash_password

MIN_PASSWORD_LENGTH = 10


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    username = sys.argv[1].strip()
    from_env = os.environ.get("UCAS_ADMIN_PASSWORD")
    password = from_env if from_env is not None else getpass.getpass("Password: ")
    if len(password) < MIN_PASSWORD_LENGTH:
        print(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
        return 1
    if from_env is None and password != getpass.getpass("Repeat password: "):
        print("Passwords do not match.")
        return 1

    with SessionLocal() as db:
        admin = db.scalar(select(Administrator).where(Administrator.username == username))
        if admin:
            admin.password_hash = hash_password(password)
            admin.failed_logins = 0
            admin.locked_until = None
            print(f"Password reset for '{username}'.")
        else:
            db.add(Administrator(username=username, password_hash=hash_password(password)))
            print(f"Administrator '{username}' created.")
        db.commit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
