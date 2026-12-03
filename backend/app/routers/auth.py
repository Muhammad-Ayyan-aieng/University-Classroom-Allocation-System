from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select

from app.config import LOCKOUT_MINUTES, MAX_FAILED_LOGINS
from app.deps import CurrentAdmin, DbSession
from app.models import Administrator
from app.security import create_access_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AdminOut(BaseModel):
    id: int
    username: str


@router.post("/login", response_model=TokenOut)
def login(db: DbSession, form: Annotated[OAuth2PasswordRequestForm, Depends()]) -> TokenOut:
    invalid = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password"
    )
    admin = db.scalar(select(Administrator).where(Administrator.username == form.username))
    if admin is None:
        raise invalid

    now = datetime.now(UTC)
    if admin.locked_until and admin.locked_until > now:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Account temporarily locked after repeated failed logins. Try again later.",
        )

    if not verify_password(form.password, admin.password_hash):
        admin.failed_logins += 1
        if admin.failed_logins >= MAX_FAILED_LOGINS:
            admin.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            admin.failed_logins = 0
        db.commit()
        raise invalid

    admin.failed_logins = 0
    admin.locked_until = None
    db.commit()
    return TokenOut(access_token=create_access_token(admin.id))


@router.get("/me", response_model=AdminOut)
def me(admin: CurrentAdmin) -> AdminOut:
    return AdminOut(id=admin.id, username=admin.username)
