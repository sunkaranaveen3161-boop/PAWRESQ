from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_settings = get_settings()

_engine_options = {}
if _settings.DATABASE_URL.startswith("mysql"):
    # Reads see the latest committed data (MySQL's default, REPEATABLE READ, would keep showing
    # the snapshot from the first read of the transaction, even after a row lock is taken).
    _engine_options["isolation_level"] = "READ COMMITTED"

engine = create_engine(
    _settings.DATABASE_URL,
    pool_pre_ping=True,   # drop dead connections (MySQL closes idle ones)
    pool_recycle=3600,
    future=True,
    **_engine_options,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session_factory() -> sessionmaker:
    """Background tasks open their own session (the request's session is closed by then).
    A dependency so tests can point it at their database."""
    return SessionLocal


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()  # never keep half-made changes from a failed request
        raise
    finally:
        db.close()
