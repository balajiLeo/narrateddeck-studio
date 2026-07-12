"""SQLite engine/session management."""
from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from ...config import settings


class Base(DeclarativeBase):
    pass


_engine = None
_session_factory = None


def get_engine():
    global _engine, _session_factory
    if _engine is None:
        settings.ensure_dirs()
        _engine = create_engine(f"sqlite:///{settings.db_path}",
                                connect_args={"check_same_thread": False,
                                              "timeout": 15})

        @event.listens_for(_engine, "connect")
        def _configure_sqlite(dbapi_connection, _record):
            # WAL lets readers (UI polling) coexist with the worker's writes;
            # busy_timeout prevents 'database is locked' races.
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=15000")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()

        _session_factory = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def get_session() -> Session:
    get_engine()
    assert _session_factory is not None
    return _session_factory()


def init_db() -> None:
    from . import models  # noqa: F401
    Base.metadata.create_all(get_engine())
