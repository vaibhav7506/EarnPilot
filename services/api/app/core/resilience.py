from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic


def bounded_backoff(
    attempt: int,
    *,
    base_seconds: float = 0.25,
    cap_seconds: float = 5.0,
    jitter: Callable[[float, float], float] = random.uniform,
) -> float:
    if attempt < 0 or base_seconds <= 0 or cap_seconds <= 0:
        raise ValueError("invalid backoff bounds")
    ceiling = min(cap_seconds, base_seconds * (2.0**attempt))
    delay: float = ceiling + float(jitter(0.0, ceiling / 2))
    return cap_seconds if delay > cap_seconds else delay


@dataclass
class CircuitBreaker:
    failure_threshold: int = 3
    recovery_seconds: float = 60.0
    clock: Callable[[], float] = monotonic
    failures: int = 0
    opened_at: float | None = None

    def allow(self) -> bool:
        if self.opened_at is None:
            return True
        return self.clock() - self.opened_at >= self.recovery_seconds

    def success(self) -> None:
        self.failures = 0
        self.opened_at = None

    def failure(self) -> None:
        self.failures += 1
        if self.failures >= self.failure_threshold:
            self.opened_at = self.clock()
