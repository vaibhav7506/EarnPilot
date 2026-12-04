from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class NotificationResult:
    status: str
    provider_reference: str | None
    safe_metadata: dict[str, Any]


class ApprovalNotifier(Protocol):
    def send_review_notice(
        self, *, target_label: str, review_url: str, expires_at: str, risk_level: str
    ) -> NotificationResult: ...


class DisabledApprovalNotifier:
    def send_review_notice(
        self, *, target_label: str, review_url: str, expires_at: str, risk_level: str
    ) -> NotificationResult:
        return NotificationResult("DISABLED", None, {"reason": "notification_not_configured"})


class CloudflareEmailNotifier:
    """Transactional review-link notification; it can never decide or execute an approval."""

    def __init__(self, *, account_id: str, api_token: str, sender: str, recipient: str) -> None:
        self._endpoint = (
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/email/sending/send"
        )
        self._token = api_token
        self._sender = sender
        self._recipient = recipient

    def send_review_notice(
        self, *, target_label: str, review_url: str, expires_at: str, risk_level: str
    ) -> NotificationResult:
        subject = "EarnPilot approval review requested"
        text = (
            "An exact artifact is awaiting review.\n\n"
            f"Target: {target_label}\nRisk: {risk_level}\nExpires: {expires_at}\n"
            f"Open review: {review_url}\n\n"
            "This link opens the authenticated review page. It does not execute the action."
        )
        payload = json.dumps(
            {
                "to": self._recipient,
                "from": {"address": self._sender, "name": "EarnPilot"},
                "subject": subject,
                "text": text,
            }
        ).encode()
        request = Request(
            self._endpoint,
            data=payload,
            method="POST",
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=15) as response:
                body = json.loads(response.read())
        except (HTTPError, URLError, TimeoutError) as exc:
            return NotificationResult(
                "FAILED", None, {"error_type": type(exc).__name__, "retryable": False}
            )
        result = body.get("result", {}) if isinstance(body, dict) else {}
        status = "SENT" if body.get("success") else "FAILED"
        # Addresses and response bodies are intentionally not persisted.
        counts = {
            key: len(result.get(key, [])) for key in ("delivered", "queued", "permanent_bounces")
        }
        return NotificationResult(status, None, counts)
