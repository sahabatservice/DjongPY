"""Resilience primitives including a thread-safe sync/async `CircuitBreaker` state machine."""

from __future__ import annotations

import inspect
import threading
import time
from typing import Any, Callable


class CircuitBreakerOpenError(RuntimeError):
    """Raised when a call is rejected because the circuit breaker is in the OPEN state."""


class CircuitBreaker:
    """Three-state (`CLOSED`, `OPEN`, `HALF_OPEN`) circuit breaker supporting sync and async callables."""

    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"

    def __init__(
        self,
        *,
        failure_threshold: int = 5,
        reset_timeout: float = 30.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        """Initializes the circuit breaker with failure threshold, reset timeout, and optional clock."""
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        if reset_timeout < 0:
            raise ValueError("reset_timeout must be >= 0")

        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._state = self.CLOSED
        self._failure_count = 0
        self._opened_at: float | None = None

    @property
    def state(self) -> str:
        """Returns the current state, transitioning `OPEN` -> `HALF_OPEN` after `reset_timeout`."""
        with self._lock:
            if (
                self._state == self.OPEN
                and self._opened_at is not None
                and (self._clock() - self._opened_at) >= self.reset_timeout
            ):
                self._state = self.HALF_OPEN
            return self._state

    @property
    def failure_count(self) -> int:
        """Returns the current consecutive failure count."""
        with self._lock:
            return self._failure_count

    def reset(self) -> None:
        """Manually resets the circuit breaker back to `CLOSED`."""
        with self._lock:
            self._state = self.CLOSED
            self._failure_count = 0
            self._opened_at = None

    def _before_call(self) -> None:
        """Raises `CircuitBreakerOpenError` if the breaker is currently OPEN."""
        if self.state == self.OPEN:
            raise CircuitBreakerOpenError("Circuit breaker is OPEN")

    def _on_success(self) -> None:
        """Resets failure state and closes the circuit after a successful call."""
        with self._lock:
            self._failure_count = 0
            self._state = self.CLOSED
            self._opened_at = None

    def _on_failure(self) -> None:
        """Records a call failure and opens the circuit when the threshold is reached."""
        with self._lock:
            self._failure_count += 1
            if self._state == self.HALF_OPEN or self._failure_count >= self.failure_threshold:
                self._state = self.OPEN
                self._opened_at = self._clock()

    def execute(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Executes a synchronous or asynchronous callable through the circuit breaker."""
        if inspect.iscoroutinefunction(fn):
            async def _run_async() -> Any:
                """Awaits the coroutine callable while tracking circuit breaker state."""
                self._before_call()
                try:
                    result = await fn(*args, **kwargs)
                except Exception:
                    self._on_failure()
                    raise
                self._on_success()
                return result

            return _run_async()

        self._before_call()
        try:
            result = fn(*args, **kwargs)
        except Exception:
            self._on_failure()
            raise

        if inspect.isawaitable(result):
            async def _await_result() -> Any:
                """Awaits a returned awaitable while updating circuit breaker state."""
                try:
                    awaited = await result
                except Exception:
                    self._on_failure()
                    raise
                self._on_success()
                return awaited

            return _await_result()

        self._on_success()
        return result
