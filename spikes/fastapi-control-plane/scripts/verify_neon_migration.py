from __future__ import annotations

import hashlib
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


PROBE_TABLE = "phase2_alembic_probe"
VERSION_TABLE = "alembic_version_phase2_spike"
EXPECTED_REVISION = "20260719_0001"
EXPECTED_BRANCH_ACK = "phase2-validation"


def query_value(url: URL, key: str) -> str | None:
    value = url.query.get(key)
    if isinstance(value, tuple):
        return value[0] if value else None
    return value


def validated_url() -> tuple[URL, str]:
    raw_url = os.environ.get("DATABASE_URL")
    if not raw_url:
        raise SystemExit("DATABASE_URL is required in this PowerShell process")

    if os.environ.get("PHASE2_NEON_BRANCH") != EXPECTED_BRANCH_ACK:
        raise SystemExit(
            "Set PHASE2_NEON_BRANCH=phase2-validation only after selecting that "
            "disposable branch in the Neon Connect dialog"
        )

    try:
        url = make_url(raw_url.strip())
    except ArgumentError as exc:
        raise SystemExit("DATABASE_URL is not a valid SQLAlchemy URL") from exc

    host = url.host or ""
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise SystemExit("Use a PostgreSQL/Psycopg 3 connection URL")
    if not host.endswith(".neon.tech"):
        raise SystemExit("DATABASE_URL does not target a Neon endpoint")
    if "-pooler." in host:
        raise SystemExit("Use the direct (non-pooler) Neon URL for this migration")
    if query_value(url, "sslmode") not in {"require", "verify-full"}:
        raise SystemExit("DATABASE_URL must set sslmode=require or verify-full")
    if query_value(url, "channel_binding") != "require":
        raise SystemExit("DATABASE_URL must set channel_binding=require")

    database = url.database
    if database and database.startswith("/"):
        database = database[1:]
    if not database or database.startswith("/"):
        raise SystemExit("DATABASE_URL must contain one non-empty database name")

    url = url.set(drivername="postgresql+psycopg", database=database)
    fingerprint = hashlib.sha256(host.encode("utf-8")).hexdigest()[:12]
    return url, fingerprint


def table_exists(engine, name: str) -> bool:
    return inspect(engine).has_table(name)


def verify_connection_security(connection) -> dict[str, str]:
    driver_connection = connection.connection.driver_connection
    parameters = driver_connection.info.get_parameters()
    if parameters.get("sslmode") not in {"require", "verify-full"}:
        raise RuntimeError("Active Psycopg connection does not require TLS")
    if parameters.get("channel_binding") != "require":
        raise RuntimeError("Active Psycopg connection does not require channel binding")

    # Neon proxies every client connection. pg_stat_ssl describes the compute-side
    # backend leg, whereas this libpq state describes the client connection whose
    # security properties the Phase 2 gate must prove.
    try:
        tls_active = bool(driver_connection.pgconn.ssl_in_use)
    except (AttributeError, NotImplementedError) as exc:
        raise RuntimeError("Psycopg/libpq cannot prove TLS state") from exc
    if not tls_active:
        raise RuntimeError("Psycopg/libpq reports that TLS is not active")

    backend = connection.execute(
        text("SELECT current_setting('server_version') AS server_version")
    ).mappings().one()

    return {
        "server_version": str(backend["server_version"]),
        "tls": "active-libpq",
        "channel_binding": "require",
    }


def main() -> None:
    url, endpoint_fingerprint = validated_url()
    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    engine = create_engine(
        url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 15},
    )

    try:
        with engine.connect() as connection:
            security = verify_connection_security(connection)
        print(
            "PASS connection: Neon endpoint fingerprint="
            f"{endpoint_fingerprint}, PostgreSQL={security['server_version']}, "
            f"TLS={security['tls']}, channel_binding={security['channel_binding']}"
        )

        if table_exists(engine, PROBE_TABLE) or table_exists(engine, VERSION_TABLE):
            raise RuntimeError(
                "Disposable probe objects already exist; inspect the branch before rerunning"
            )

        command.upgrade(config, "head")
        with engine.connect() as connection:
            revision = connection.execute(
                text(f'SELECT version_num FROM "{VERSION_TABLE}"')
            ).scalar_one()
        if revision != EXPECTED_REVISION or not table_exists(engine, PROBE_TABLE):
            raise RuntimeError("Alembic upgrade verification failed")
        print(f"PASS upgrade: revision={revision}, marker table present")

        command.downgrade(config, "base")
        if table_exists(engine, PROBE_TABLE):
            raise RuntimeError("Alembic downgrade left the marker table behind")
        with engine.connect() as connection:
            remaining_versions = connection.execute(
                text(f'SELECT count(*) FROM "{VERSION_TABLE}"')
            ).scalar_one()
        if remaining_versions != 0:
            raise RuntimeError("Alembic downgrade left a version row behind")

        with engine.begin() as connection:
            connection.execute(text(f'DROP TABLE "{VERSION_TABLE}"'))
        if table_exists(engine, VERSION_TABLE):
            raise RuntimeError("Alembic validation version table cleanup failed")
        print("PASS downgrade: marker and validation version tables absent")
        print(
            "PASS reversible Neon/Alembic validation: "
            "branch=phase2-validation (operator-confirmed)"
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
