"""Database engine and session management (SQLAlchemy 2.x)."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


def _normalise_url(url: str) -> str:
    # Hosting providers hand out `postgres://`; SQLAlchemy + psycopg3 wants this form.
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


class Base(DeclarativeBase):
    pass


def build_engine(url: str | None = None):
    url = _normalise_url(url or get_settings().database_url)
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    # Serverless (Vercel) + Supabase transaction pooler: no client-side pool (the
    # pooler is the pool) and no server-side prepared statements (not supported
    # across pooled transactions).
    return create_engine(url, poolclass=NullPool, connect_args={"prepare_threshold": None, "connect_timeout": 10})


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
