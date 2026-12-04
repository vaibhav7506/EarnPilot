from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_CONFIG = ROOT / "services" / "api" / "alembic.ini"
EXPECTED_HEAD = "20260724_0010"


def main() -> None:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("DATABASE_URL is required for migration validation")
    os.environ.setdefault("APP_ENV", "development")
    os.environ.setdefault("APP_VERSION", "migration-check")
    os.environ.setdefault("ARTIFACT_STORAGE_PROVIDER", "filesystem")
    os.environ.setdefault("ARTIFACT_LOCAL_ROOT", str(ROOT / ".local" / "artifacts"))

    config = Config(str(ALEMBIC_CONFIG))
    command.upgrade(config, "head")
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
        if revision != EXPECTED_HEAD:
            raise RuntimeError(f"Expected migration head {EXPECTED_HEAD}, found {revision}")

        command.downgrade(config, "base")
        with engine.connect() as connection:
            remaining = connection.execute(
                text("SELECT count(*) FROM alembic_version")
            ).scalar_one()
        if remaining != 0:
            raise RuntimeError("Migration downgrade left a revision row")

        command.upgrade(config, "head")
        print(f"PASS: Alembic upgrade/downgrade/upgrade head={EXPECTED_HEAD}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
