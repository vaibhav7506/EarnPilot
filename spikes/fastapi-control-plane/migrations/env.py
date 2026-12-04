from __future__ import annotations

import os

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


def query_value(url: URL, key: str) -> str | None:
    value = url.query.get(key)
    if isinstance(value, tuple):
        return value[0] if value else None
    return value


def database_url() -> URL:
    raw_url = os.environ.get("DATABASE_URL")
    if not raw_url:
        raise RuntimeError("DATABASE_URL is required")

    try:
        url = make_url(raw_url.strip())
    except ArgumentError as exc:
        raise RuntimeError("DATABASE_URL is not a valid SQLAlchemy URL") from exc

    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise RuntimeError("DATABASE_URL must use Psycopg 3/PostgreSQL")
    if not url.host or not url.host.endswith(".neon.tech"):
        raise RuntimeError("DATABASE_URL must target a Neon endpoint")
    if "-pooler." in url.host:
        raise RuntimeError("Use the direct (non-pooler) Neon URL for migrations")
    if query_value(url, "sslmode") not in {"require", "verify-full"}:
        raise RuntimeError("DATABASE_URL must require TLS")
    if query_value(url, "channel_binding") != "require":
        raise RuntimeError("DATABASE_URL must set channel_binding=require")

    database = url.database
    if database and database.startswith("/"):
        database = database[1:]
    if not database or database.startswith("/"):
        raise RuntimeError("DATABASE_URL must contain one non-empty database name")
    return url.set(drivername="postgresql+psycopg", database=database)


def run_migrations_offline() -> None:
    raise RuntimeError("This validation migration must run online")


def run_migrations_online() -> None:
    engine = create_engine(
        database_url(),
        pool_pre_ping=True,
        connect_args={"connect_timeout": 15},
    )
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=None,
                transaction_per_migration=True,
                version_table="alembic_version_phase2_spike",
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
