from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

from sqlalchemy.dialects.postgresql.psycopg import PGDialect_psycopg


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "verify_neon_migration", ROOT / "scripts" / "verify_neon_migration.py"
)
assert SPEC and SPEC.loader
PROBE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROBE)


class FakeResult:
    def __init__(self, row: dict[str, object]) -> None:
        self.row = row

    def mappings(self) -> "FakeResult":
        return self

    def one(self) -> dict[str, object]:
        return self.row


class FakeConnection:
    def __init__(
        self,
        *,
        ssl_in_use: bool = True,
        sslmode: str = "require",
        channel_binding: str = "require",
    ) -> None:
        info = SimpleNamespace(
            get_parameters=lambda: {
                "sslmode": sslmode,
                "channel_binding": channel_binding,
            },
        )
        driver = SimpleNamespace(
            info=info,
            pgconn=SimpleNamespace(ssl_in_use=ssl_in_use),
        )
        self.connection = SimpleNamespace(driver_connection=driver)

    def execute(self, _statement: object) -> FakeResult:
        return FakeResult({"server_version": "17.test"})


class NeonUrlRegressionTests(unittest.TestCase):
    def setUp(self) -> None:
        os.environ["PHASE2_NEON_BRANCH"] = "phase2-validation"

    def tearDown(self) -> None:
        os.environ.pop("DATABASE_URL", None)
        os.environ.pop("PHASE2_NEON_BRANCH", None)

    def normalized_connect_args(self, path: str) -> dict[str, object]:
        os.environ["DATABASE_URL"] = (
            "postgresql://user:password@"
            "ep-test.us-east-2.aws.neon.tech"
            f"{path}?sslmode=require&channel_binding=require"
        )
        url, _fingerprint = PROBE.validated_url()
        _args, kwargs = PGDialect_psycopg().create_connect_args(url)
        return kwargs

    def test_structured_url_preserves_security_query_parameters(self) -> None:
        kwargs = self.normalized_connect_args("/neondb")
        self.assertEqual(kwargs["dbname"], "neondb")
        self.assertEqual(kwargs["sslmode"], "require")
        self.assertEqual(kwargs["channel_binding"], "require")

    def test_extra_path_delimiter_preserves_security_query_parameters(self) -> None:
        kwargs = self.normalized_connect_args("//neondb")
        self.assertEqual(kwargs["dbname"], "neondb")
        self.assertEqual(kwargs["sslmode"], "require")
        self.assertEqual(kwargs["channel_binding"], "require")


class TlsGateRegressionTests(unittest.TestCase):
    def test_accepts_libpq_tls_on_same_active_backend(self) -> None:
        evidence = PROBE.verify_connection_security(FakeConnection())
        self.assertEqual(evidence["tls"], "active-libpq")
        self.assertEqual(evidence["channel_binding"], "require")

    def test_rejects_inactive_libpq_tls(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "TLS is not active"):
            PROBE.verify_connection_security(FakeConnection(ssl_in_use=False))

    def test_rejects_missing_channel_binding_requirement(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "channel binding"):
            PROBE.verify_connection_security(
                FakeConnection(channel_binding="prefer")
            )

    def test_rejects_nonrequiring_tls_mode(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "does not require TLS"):
            PROBE.verify_connection_security(
                FakeConnection(sslmode="prefer")
            )


if __name__ == "__main__":
    unittest.main()
