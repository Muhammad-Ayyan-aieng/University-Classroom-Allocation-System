from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def connect_args(url: str) -> dict:
    # A Neon pooled host ("-pooler") goes through PgBouncer in transaction mode. psycopg 3 would
    # otherwise switch repeated queries to server-side prepared statements, which are tied to
    # one server connection; turning that off keeps every query safe behind the pooler.
    host = make_url(url).host or ""
    return {"prepare_threshold": None} if "-pooler" in host else {}


_url = get_settings().database_url
engine = create_engine(_url, pool_pre_ping=True, connect_args=connect_args(_url))
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
