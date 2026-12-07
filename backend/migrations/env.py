import logging
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.exc import ArgumentError, NoSuchModuleError

# Ensure the backend directory is importable regardless of the working directory.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.models  # noqa: F401  # Register future ORM models on Base.metadata
from app.core.config import settings
from app.core.database import Base, _normalize_database_url

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

logger = logging.getLogger("alembic.env")

target_metadata = Base.metadata


def _get_database_url() -> str:
    """Resolve and normalize DATABASE_URL from application settings without logging secrets."""
    raw_url = (settings.DATABASE_URL or "").strip()
    if not raw_url:
        logger.error("DATABASE_URL is not configured for Alembic migrations.")
        raise RuntimeError(
            "DATABASE_URL is not configured. Set DATABASE_URL in backend/.env or environment variables."
        )
    return _normalize_database_url(raw_url)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode using the configured database URL."""
    url = _get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode using a SQLAlchemy Engine."""
    url = _get_database_url()
    try:
        connectable = create_engine(
            url,
            poolclass=pool.NullPool,
        )
    except (ArgumentError, NoSuchModuleError) as exc:
        logger.error("Invalid DATABASE_URL configuration for Alembic migrations.")
        raise ValueError("Invalid DATABASE_URL configuration.") from exc

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
