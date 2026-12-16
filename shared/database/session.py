"""SQLAlchemy engine and session management."""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from shared.config import Settings, get_settings


def _normalize_database_url(url: str) -> str:
    """Ensure Postgres URLs use the installed psycopg v3 driver."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create SQLAlchemy engine with appropriate options for Postgres or SQLite."""
    url = _normalize_database_url(database_url or get_settings().database_url)
    connect_args: dict[str, object] = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    return create_engine(url, pool_pre_ping=True, connect_args=connect_args)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create configured SQLAlchemy session factory."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_session_factory(settings: Settings | None = None) -> sessionmaker[Session]:
    """Return lazily initialized global session factory."""
    global _engine, _session_factory
    if _session_factory is None:
        cfg = settings or get_settings()
        _engine = create_db_engine(cfg.database_url)
        _session_factory = create_session_factory(_engine)
    return _session_factory


def get_db() -> Generator[Session]:
    """Yield a database session per request and ensure closure."""
    factory = get_session_factory()
    db = factory()
    try:
        yield db
    finally:
        db.close()
