"""SQLAlchemy 2.0 synchronous database setup (decision B1).

Why synchronous? For a modular monolith prototype, plain `def` FastAPI
endpoints with synchronous SQLAlchemy are simpler to write, test and debug.
Heavy work (imports, embeddings, forecasts) moves to Celery in M3.

Note: In M2, `get_db()` will also run `SET LOCAL app.current_org = ...`
at the start of each tenant-scoped transaction so PostgreSQL RLS enforces
isolation automatically.
"""

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config.settings import get_settings


class Base(DeclarativeBase):
    """Declarative base shared by all SQLAlchemy models (added starting M2)."""


@lru_cache
def get_engine() -> Engine:
    """Create and cache the SQLAlchemy engine using the restricted runtime role."""
    settings = get_settings()
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 2},
    )


def get_session_factory() -> sessionmaker[Session]:
    """Return a session factory bound to the runtime engine."""
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield one database session per request and always close it."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def check_database_connection() -> dict[str, str]:
    """Run a lightweight SELECT 1 against PostgreSQL.

    Never fakes a healthy database: returns 'connected' only if PostgreSQL
    actually responds, and 'unreachable' otherwise (with no credentials leaked).
    """
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "connected", "detail": "PostgreSQL responded to SELECT 1."}
    except SQLAlchemyError:
        return {
            "status": "unreachable",
            "detail": "PostgreSQL is not reachable at the configured DATABASE_URL.",
        }
    except Exception:
        return {
            "status": "error",
            "detail": "Unexpected error while checking PostgreSQL connectivity.",
        }
