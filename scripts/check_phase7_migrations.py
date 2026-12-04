from __future__ import annotations

import os
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from app.core.config import get_settings  # noqa: E402

CONFIG_PATH = ROOT / "services" / "api" / "alembic.ini"
HEAD = "20260719_0004"
PREVIOUS_HEAD = "20260719_0003"
DATABASES = ("earnpilot_phase7_empty_validation", "earnpilot_phase7_existing_validation")
VALIDATION_PREFIX = "earnpilot_phase7_"


def _assert_safe(name: str) -> None:
    if name not in DATABASES or not name.startswith(VALIDATION_PREFIX):
        raise RuntimeError("refusing to manage an unexpected database")


def _database_url(base_url: str, name: str) -> str:
    _assert_safe(name)
    return make_url(base_url).set(database=name).render_as_string(hide_password=False)


def _migrate(url: str, target: str, *, downgrade: bool = False) -> None:
    os.environ["DATABASE_URL"] = url
    get_settings.cache_clear()
    operation = command.downgrade if downgrade else command.upgrade
    operation(Config(str(CONFIG_PATH)), target)


def main() -> None:
    base_url = os.environ.get("DATABASE_URL")
    if not base_url:
        raise SystemExit("DATABASE_URL is required")
    admin_url = make_url(base_url).set(database="postgres")
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    admin_connected = False
    try:
        with admin.connect() as connection:
            admin_connected = True
            for name in DATABASES:
                _assert_safe(name)
                connection.execute(
                    text(
                        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                        "WHERE datname = :name AND pid <> pg_backend_pid()"
                    ),
                    {"name": name},
                )
                connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{name}"')
                connection.exec_driver_sql(f'CREATE DATABASE "{name}"')

        empty_url = _database_url(base_url, DATABASES[0])
        _migrate(empty_url, "head")
        _migrate(empty_url, "base", downgrade=True)
        _migrate(empty_url, "head")

        existing_url = _database_url(base_url, DATABASES[1])
        _migrate(existing_url, PREVIOUS_HEAD)
        existing = create_engine(existing_url)
        try:
            with existing.begin() as connection:
                connection.execute(
                    text(
                        "INSERT INTO source_adapters "
                        "(id, name, adapter_type, enabled, public_config) VALUES "
                        "(gen_random_uuid(), 'phase7-preservation-marker', "
                        "'fixture', true, '{}'::jsonb)"
                    )
                )
            _migrate(existing_url, "head")
            with existing.connect() as connection:
                marker = connection.execute(
                    text(
                        "SELECT count(*) FROM source_adapters "
                        "WHERE name = 'phase7-preservation-marker'"
                    )
                ).scalar_one()
                revision = connection.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar_one()
            if marker != 1 or revision != HEAD:
                raise RuntimeError(
                    "existing database upgrade did not preserve data at the expected head"
                )
        finally:
            existing.dispose()
        print(f"PASS: empty reversible and existing-data upgrade head={HEAD}")
    finally:
        os.environ["DATABASE_URL"] = base_url
        get_settings.cache_clear()
        if admin_connected:
            with admin.connect() as connection:
                for name in DATABASES:
                    _assert_safe(name)
                    connection.execute(
                        text(
                            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                            "WHERE datname = :name AND pid <> pg_backend_pid()"
                        ),
                        {"name": name},
                    )
                    connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{name}"')
        admin.dispose()


if __name__ == "__main__":
    main()
