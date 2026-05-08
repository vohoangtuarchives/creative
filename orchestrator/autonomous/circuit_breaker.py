"""
Circuit Breaker pattern for API resilience.
States: CLOSED → OPEN → HALF_OPEN → CLOSED
"""
import logging
import time
import threading
from enum import Enum
from typing import Callable, Optional
from datetime import datetime


class State(Enum):
    CLOSED = "closed"       # Normal operation
    OPEN = "open"           # Failing, reject fast
    HALF_OPEN = "half_open" # Testing if recovered


class CircuitBreaker:
    """
    Circuit breaker for external API calls.
    
    - CLOSED: Requests pass through. Count failures.
    - OPEN: After failure_threshold failures, reject for timeout seconds.
    - HALF_OPEN: After timeout, allow 1 test request.
      - If success → CLOSED
      - If fail → OPEN again with longer timeout
    """

    def __init__(
        self,
        name: str,
        failure_threshold: int = 3,
        recovery_timeout: float = 60.0,
        half_open_max_calls: int = 1,
        success_threshold: int = 2,
        on_state_change: Optional[Callable] = None,
    ):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_calls = half_open_max_calls
        self.success_threshold = success_threshold
        self.on_state_change = on_state_change

        self._state = State.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._half_open_calls = 0
        self._last_failure_time: Optional[float] = None
        self._lock = threading.RLock()
        self._history: list[dict] = []

    @property
    def state(self) -> State:
        with self._lock:
            return self._state

    def can_execute(self) -> bool:
        """Check if a call should be allowed through."""
        with self._lock:
            if self._state == State.CLOSED:
                return True

            if self._state == State.OPEN:
                if self._should_attempt_reset():
                    self._transition_to(State.HALF_OPEN)
                    self._half_open_calls = 0
                    return True
                return False

            if self._state == State.HALF_OPEN:
                if self._half_open_calls < self.half_open_max_calls:
                    self._half_open_calls += 1
                    return True
                return False

            return False

    def _should_attempt_reset(self) -> bool:
        if self._last_failure_time is None:
            return True
        return (time.time() - self._last_failure_time) >= self.recovery_timeout

    def record_success(self):
        """Record a successful call."""
        with self._lock:
            self._history.append({
                "time": datetime.now().isoformat(),
                "event": "success",
                "state": self._state.value,
            })
            self._history = self._history[-100:]  # Keep last 100

            if self._state == State.HALF_OPEN:
                self._success_count += 1
                if self._success_count >= self.success_threshold:
                    self._transition_to(State.CLOSED)
                    self._failure_count = 0
                    self._success_count = 0
            else:
                self._failure_count = 0
            CircuitBreakerRegistry._save_state()

    def record_failure(self):
        """Record a failed call."""
        with self._lock:
            self._history.append({
                "time": datetime.now().isoformat(),
                "event": "failure",
                "state": self._state.value,
            })
            self._history = self._history[-100:]

            self._failure_count += 1
            self._last_failure_time = time.time()

            if self._state == State.HALF_OPEN:
                self._transition_to(State.OPEN)
                # Increase timeout after repeated failures (exponential backoff)
                self.recovery_timeout = min(self.recovery_timeout * 1.5, 600)
            elif self._failure_count >= self.failure_threshold:
                self._transition_to(State.OPEN)
            CircuitBreakerRegistry._save_state()

    def _transition_to(self, new_state: State):
        if self._state != new_state:
            old_state = self._state
            self._state = new_state
            if self.on_state_change:
                try:
                    self.on_state_change(self.name, old_state.value, new_state.value)
                except Exception:
                    pass

    def call(self, fn: Callable, *args, **kwargs):
        """
        Execute fn with circuit breaker protection.
        Returns fn's result, or raises CircuitBreakerOpen if circuit is open.
        """
        if not self.can_execute():
            raise CircuitBreakerOpen(
                f"Circuit '{self.name}' is OPEN. "
                f"Retry after {self.recovery_timeout}s."
            )

        try:
            result = fn(*args, **kwargs)
            self.record_success()
            return result
        except Exception as e:
            self.record_failure()
            raise

    def report(self) -> dict:
        """Get circuit breaker status report."""
        with self._lock:
            return {
                "name": self.name,
                "state": self._state.value,
                "failure_count": self._failure_count,
                "success_count": self._success_count,
                "half_open_calls": self._half_open_calls,
                "recovery_timeout": self.recovery_timeout,
                "last_failure": datetime.fromtimestamp(self._last_failure_time).isoformat()
                    if self._last_failure_time else None,
                "history_last_10": self._history[-10:],
            }


class CircuitBreakerOpen(Exception):
    """Raised when circuit breaker is OPEN."""
    pass


import json
import os
import tempfile
from pathlib import Path

from config import LOGS_DIR

_STATE_FILE = LOGS_DIR / "circuit_breakers.json"


class CircuitBreakerRegistry:
    """Registry of circuit breakers for different services."""

    _breakers: dict[str, CircuitBreaker] = {}
    _lock = threading.Lock()

    @classmethod
    def _load_state(cls):
        """Load persisted state from disk."""
        if _STATE_FILE.exists():
            try:
                with open(_STATE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger = logging.getLogger("circuit_breaker")
                logger.warning(f"Failed to load circuit breaker state: {e}")
                return {}
        return {}

    @classmethod
    def _save_state(cls):
        """Persist state to disk atomically to avoid race conditions."""
        try:
            data = {name: cb.report() for name, cb in cls._breakers.items()}
            _STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_path = tempfile.mkstemp(dir=_STATE_FILE.parent, suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, default=str)
                os.replace(tmp_path, _STATE_FILE)
            except Exception:
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass
                raise
        except Exception as e:
            logger = logging.getLogger("circuit_breaker")
            logger.warning(f"Failed to save circuit breaker state: {e}")

    @classmethod
    def get(cls, name: str, **kwargs) -> CircuitBreaker:
        with cls._lock:
            if name not in cls._breakers:
                cb = CircuitBreaker(name=name, **kwargs)
                # Try to restore state
                state = cls._load_state().get(name, {})
                if state.get("state") == "open":
                    cb._state = State.OPEN
                    cb._failure_count = state.get("failure_count", 0)
                    cb.recovery_timeout = state.get("recovery_timeout", 60)
                    if state.get("last_failure"):
                        try:
                            cb._last_failure_time = datetime.fromisoformat(state["last_failure"]).timestamp()
                        except Exception:
                            pass
                cls._breakers[name] = cb
            return cls._breakers[name]

    @classmethod
    def report_all(cls) -> dict:
        with cls._lock:
            # Also merge with persisted state
            persisted = cls._load_state()
            live = {name: cb.report() for name, cb in cls._breakers.items()}
            # Merge: live overrides persisted
            for name in persisted:
                if name not in live:
                    live[name] = persisted[name]
            return live

    @classmethod
    def reset(cls, name: str):
        with cls._lock:
            if name in cls._breakers:
                del cls._breakers[name]
            # Also clear persisted state
            state = cls._load_state()
            if name in state:
                del state[name]
                try:
                    with open(_STATE_FILE, "w") as f:
                        json.dump(state, f, indent=2, default=str)
                except Exception:
                    pass
