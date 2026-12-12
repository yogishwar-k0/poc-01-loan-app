"""SQLAlchemy 2.0 engine, session factory, declarative Base and FastAPI dependency.

The engine is created lazily on first use so `DATABASE_URL` is read at call time
(never frozen at import), and is rebuilt if the URL changes.
"""
import threading
from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_database_url


class Base(DeclarativeBase):
    pass


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    # Only SQLite understands this pragma; other DBAPIs enforce FKs natively.
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def build_engine(url: str | None = None, **kwargs) -> Engine:
    url = url or get_database_url()
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, **kwargs)


_engine: Engine | None = None
_engine_url: str | None = None
_session_factory: sessionmaker | None = None
_lock = threading.Lock()


def _current() -> tuple[Engine, sessionmaker]:
    """The engine and session factory for the current DATABASE_URL, rebuilt only when that URL changes.

    The cache is keyed on the raw URL string (not the engine's re-rendered URL, which differs for Windows paths
    and `:memory:`), and the previous engine is disposed so its connections are not leaked.
    """
    global _engine, _engine_url, _session_factory
    url = get_database_url()
    with _lock:
        if _engine is None or url != _engine_url:
            previous = _engine
            _engine = build_engine(url)
            _engine_url = url
            _session_factory = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)
            if previous is not None:
                previous.dispose()
        return _engine, _session_factory


def get_engine() -> Engine:
    return _current()[0]


def SessionLocal() -> Session:
    return _current()[1]()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(bind: Engine | None = None) -> None:
    import app.models  # noqa: F401  (register all models on Base.metadata)

    Base.metadata.create_all(bind=bind or get_engine())
