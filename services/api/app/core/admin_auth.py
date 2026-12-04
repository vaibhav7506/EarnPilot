from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.core.errors import DomainError


@dataclass(frozen=True)
class AdminIdentity:
    github_user_id: int


def require_admin(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> AdminIdentity:
    if settings.api_auth_secret is None or settings.github_admin_user_id is None:
        raise DomainError(
            "admin_auth_not_configured", "administrator authentication is not configured", 503
        )
    admin_id = request.headers.get("x-admin-id", "")
    timestamp = request.headers.get("x-auth-timestamp", "")
    signature = request.headers.get("x-auth-signature", "")
    try:
        parsed_id = int(admin_id)
        parsed_timestamp = int(timestamp)
    except ValueError as exc:
        raise DomainError(
            "invalid_admin_assertion", "administrator assertion is invalid", 401
        ) from exc
    if parsed_id != settings.github_admin_user_id:
        raise DomainError("administrator_forbidden", "identity is not allowlisted", 403)
    now = int(datetime.now(UTC).timestamp())
    if abs(now - parsed_timestamp) > 60:
        raise DomainError("expired_admin_assertion", "administrator assertion has expired", 401)
    message = f"{parsed_id}:{parsed_timestamp}".encode()
    candidates = [settings.api_auth_secret]
    if settings.api_auth_previous_secret is not None:
        candidates.append(settings.api_auth_previous_secret)
    if not any(
        hmac.compare_digest(
            signature,
            hmac.new(secret.get_secret_value().encode(), message, hashlib.sha256).hexdigest(),
        )
        for secret in candidates
    ):
        raise DomainError("invalid_admin_assertion", "administrator assertion is invalid", 401)
    return AdminIdentity(parsed_id)
