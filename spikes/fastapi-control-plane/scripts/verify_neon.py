from __future__ import annotations

import os
from urllib.parse import parse_qs, urlparse

from sqlalchemy import create_engine, text


url = os.environ.get("DATABASE_URL")
if not url:
    raise SystemExit("DATABASE_URL is required")
parsed = urlparse(url)
if parsed.scheme not in {"postgresql+psycopg", "postgresql"}:
    raise SystemExit("Use the Psycopg 3 SQLAlchemy URL scheme: postgresql+psycopg://")
sslmode = parse_qs(parsed.query).get("sslmode", [None])[0]
if sslmode not in {"require", "verify-full"}:
    raise SystemExit("DATABASE_URL must set sslmode=require or sslmode=verify-full")

engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 10})
with engine.connect() as connection:
    result = connection.execute(
        text("SELECT 1 AS value, current_database() AS database_name")
    ).mappings().one()
engine.dispose()
assert result["value"] == 1
print(f"PASS: TLS-required Psycopg/SQLAlchemy connection to database {result['database_name']!r}")

