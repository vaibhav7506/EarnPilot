from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

REDACTED = "[REDACTED]"
_SENSITIVE_KEY = re.compile(
    r"(authorization|cookie|password|passwd|secret|token|api[_-]?key|"
    r"access[_-]?key|client[_-]?secret|database[_-]?url|private[_-]?key)",
    re.IGNORECASE,
)
_BEARER = re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]+")
_GITHUB_TOKEN = re.compile(r"\b(?:gh[opusr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")
_URL_CREDENTIAL = re.compile(r"(?i)(://[^:/\s]+:)[^@\s]+(@)")
_QUERY_SECRET = re.compile(r"(?i)([?&](?:token|key|signature|credential|password|secret)=)[^&\s]+")


def redact_text(value: str) -> str:
    value = _BEARER.sub(lambda match: f"{match.group(1)} {REDACTED}", value)
    value = _GITHUB_TOKEN.sub(REDACTED, value)
    value = _URL_CREDENTIAL.sub(rf"\1{REDACTED}\2", value)
    return _QUERY_SECRET.sub(rf"\1{REDACTED}", value)


def redact(value: Any, *, key: str | None = None) -> Any:
    """Recursively sanitize values before they cross a logging boundary."""
    if key is not None and _SENSITIVE_KEY.search(key):
        return REDACTED
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, Mapping):
        return {str(item_key): redact(item, key=str(item_key)) for item_key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [redact(item) for item in value]
    return value
