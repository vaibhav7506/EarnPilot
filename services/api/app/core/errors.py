from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class DomainError(Exception):
    code: str
    message: str
    status_code: int
    details: dict[str, Any] = field(default_factory=dict)


class NotFoundError(DomainError):
    def __init__(self, resource: str) -> None:
        super().__init__("not_found", f"{resource} was not found", 404)


class ConflictError(DomainError):
    def __init__(self, code: str, message: str, **details: Any) -> None:
        super().__init__(code, message, 409, details)


class UnauthorizedError(DomainError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(code, message, 401)


class InvalidTransitionError(DomainError):
    def __init__(self, current: str, requested: str) -> None:
        super().__init__(
            "invalid_state_transition",
            f"transition from {current} to {requested} is not allowed",
            422,
            {"current_state": current, "requested_state": requested},
        )
