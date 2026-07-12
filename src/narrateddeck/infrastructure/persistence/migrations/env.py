"""Alembic environment; URL derives from application settings."""
from __future__ import annotations

from alembic import context
from sqlalchemy import create_engine

from narrateddeck.config import settings
from narrateddeck.infrastructure.persistence import models  # noqa: F401
from narrateddeck.infrastructure.persistence.db import Base

target_metadata = Base.metadata


def run_migrations_online() -> None:
    settings.ensure_dirs()
    engine = create_engine(f"sqlite:///{settings.db_path}")
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata,
                          render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
