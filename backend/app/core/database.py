import logging
from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import ArgumentError, NoSuchModuleError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Declarative base class for SQLAlchemy ORM models."""


def _normalize_database_url(database_url: str) -> str:
    """Normalize PostgreSQL URLs to use the installed psycopg (v3) driver."""
    url = database_url.strip()
    if url.startswith("postgres://"):
        return f"postgresql+psycopg://{url[len('postgres://'):]}"
    if url.startswith("postgresql://"):
        return f"postgresql+psycopg://{url[len('postgresql://'):]}"
    return url


def _build_engine(database_url: str) -> Engine | None:
    """Create a synchronous SQLAlchemy engine if DATABASE_URL is configured."""
    normalized_url = _normalize_database_url(database_url)
    if not normalized_url:
        return None

    try:
        return create_engine(
            normalized_url,
            pool_pre_ping=True,
        )
    except (ArgumentError, NoSuchModuleError) as exc:
        logger.error("Invalid DATABASE_URL configuration.")
        raise ValueError("Invalid DATABASE_URL configuration.") from exc


engine: Engine | None = _build_engine(settings.DATABASE_URL)

SessionLocal: sessionmaker[Session] = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


@contextmanager
def db_session_scope() -> Generator[Session, None, None]:
    """Yield a short-lived synchronous database session and always close it."""
    if engine is None and SessionLocal.kw.get("bind") is None:
        logger.error("Database access attempted while DATABASE_URL is not configured.")
        raise RuntimeError(
            "DATABASE_URL is not configured. Set DATABASE_URL before accessing the database."
        )

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_session_factory() -> Callable[[], AbstractContextManager[Session]]:
    """FastAPI dependency returning a short-lived session context-manager factory."""
    return db_session_scope


def get_db() -> Generator[Session, None, None]:
    """Yield a synchronous database session and ensure it is closed after use."""
    with db_session_scope() as db:
        yield db
