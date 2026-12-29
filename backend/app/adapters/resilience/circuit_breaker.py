import threading
import time
from collections.abc import Callable
from typing import Literal

CircuitState = Literal["CLOSED", "OPEN", "HALF_OPEN"]


class CircuitBreakerOpenError(RuntimeError):
    """Raised when a call is rejected because the circuit breaker is OPEN."""


class CircuitBreaker:
    """Thread-safe Circuit Breaker with CLOSED -> OPEN -> HALF_OPEN state transitions."""

    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        cooldown_seconds: float = 30.0,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be at least 1")
        if cooldown_seconds < 0:
            raise ValueError("cooldown_seconds must be non-negative")

        self._failure_threshold = failure_threshold
        self._cooldown_seconds = cooldown_seconds
        self._clock_fn = clock_fn
        self._lock = threading.Lock()
        self._state: CircuitState = "CLOSED"
        self._consecutive_failures = 0
        self._opened_at: float | None = None
        self._half_open_probe_in_flight = False

    def _refresh_state_locked(self) -> CircuitState:
        if (
            self._state == "OPEN"
            and self._opened_at is not None
            and (self._clock_fn() - self._opened_at) >= self._cooldown_seconds
        ):
            self._state = "HALF_OPEN"
            self._half_open_probe_in_flight = False
        return self._state

    @property
    def state(self) -> CircuitState:
        with self._lock:
            return self._refresh_state_locked()

    @property
    def consecutive_failures(self) -> int:
        with self._lock:
            return self._consecutive_failures

    def allow_request(self) -> bool:
        """Return True if a primary request is permitted; False when circuit is OPEN."""
        with self._lock:
            current = self._refresh_state_locked()
            if current == "CLOSED":
                return True
            if current == "HALF_OPEN":
                if not self._half_open_probe_in_flight:
                    self._half_open_probe_in_flight = True
                    return True
                return False
            return False

    def record_success(self) -> None:
        """Reset failure counters and close the circuit."""
        with self._lock:
            self._state = "CLOSED"
            self._consecutive_failures = 0
            self._opened_at = None
            self._half_open_probe_in_flight = False

    def record_failure(self) -> None:
        """Record a transient failure; open the circuit if threshold is reached or probe fails."""
        with self._lock:
            current = self._refresh_state_locked()
            if current == "HALF_OPEN":
                self._state = "OPEN"
                self._opened_at = self._clock_fn()
                self._half_open_probe_in_flight = False
                return

            self._consecutive_failures += 1
            if self._consecutive_failures >= self._failure_threshold:
                self._state = "OPEN"
                self._opened_at = self._clock_fn()
                self._half_open_probe_in_flight = False
