from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.models import Base

_ENGINE: Engine | None = None
_SESSION_FACTORY: sessionmaker[Session] | None = None


def get_engine(database_url: str | None = None) -> Engine:
    """Return or create SQLAlchemy engine (supports SQLite local and PostgreSQL)."""
    global _ENGINE, _SESSION_FACTORY
    url = database_url or get_settings().database_url
    if _ENGINE is not None and database_url is None:
        return _ENGINE

    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    if url.startswith("sqlite:///"):
        db_file = Path(url.replace("sqlite:///", "", 1))
        db_file.parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(url, connect_args=connect_args, future=True)
    Base.metadata.create_all(bind=engine)

    if database_url is None:
        _ENGINE = engine
        _SESSION_FACTORY = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return engine


def init_db(database_url: str | None = None) -> sessionmaker[Session]:
    """Initialize database tables and return sessionmaker."""
    engine = get_engine(database_url=database_url)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    global _SESSION_FACTORY
    if _SESSION_FACTORY is None:
        get_engine()
    assert _SESSION_FACTORY is not None
    session = _SESSION_FACTORY()
    try:
        yield session
    finally:
        session.close()
