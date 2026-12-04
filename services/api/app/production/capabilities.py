from __future__ import annotations

import base64
import hashlib
import hmac
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4


class CapabilityError(RuntimeError):
    pass


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


@dataclass(frozen=True)
class RunnerCapability:
    run_id: str
    machine_id: str
    stage: str
    input_key: str
    input_sha256: str
    output_key: str
    expires_at: int
    jti: str


def issue_capability(
    secret: str,
    *,
    run_id: str,
    machine_id: str,
    stage: str,
    input_key: str,
    input_sha256: str,
    output_key: str,
    ttl_seconds: int = 600,
    now: datetime | None = None,
) -> tuple[str, RunnerCapability]:
    if not 30 <= ttl_seconds <= 900:
        raise ValueError("Runner capability TTL must be between 30 and 900 seconds")
    moment = now or datetime.now(UTC)
    capability = RunnerCapability(
        run_id=run_id,
        machine_id=machine_id,
        stage=stage,
        input_key=input_key,
        input_sha256=input_sha256,
        output_key=output_key,
        expires_at=int((moment + timedelta(seconds=ttl_seconds)).timestamp()),
        jti=uuid4().hex,
    )
    body = _encode(json.dumps(asdict(capability), sort_keys=True, separators=(",", ":")).encode())
    signature = _encode(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest())
    return f"v1.{body}.{signature}", capability


def verify_capability(
    secret: str,
    token: str,
    *,
    expected_machine_id: str | None = None,
    now: datetime | None = None,
) -> RunnerCapability:
    try:
        version, body, signature = token.split(".")
        expected = _encode(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest())
        if version != "v1" or not hmac.compare_digest(signature, expected):
            raise CapabilityError("Runner capability signature is invalid")
        payload: dict[str, Any] = json.loads(_decode(body))
        capability = RunnerCapability(**payload)
    except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        raise CapabilityError("Runner capability is malformed") from exc
    moment = now or datetime.now(UTC)
    if capability.expires_at < int(moment.timestamp()):
        raise CapabilityError("Runner capability has expired")
    if expected_machine_id and capability.machine_id != expected_machine_id:
        raise CapabilityError("Runner capability is bound to another machine")
    return capability


def capability_fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
