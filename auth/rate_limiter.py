import threading
import time

from config import MAX_LOGIN_ATTEMPTS, LOGIN_LOCKOUT_SECONDS, LOGIN_ATTEMPT_WINDOW


class RateLimiter:
    """In-memory, thread-safe failed-attempt tracker with temporary lockout.

    Keyed by an arbitrary string (e.g. a username or an IP address). After
    ``max_attempts`` failures within ``window`` seconds, the key is locked out
    for ``lockout`` seconds. A successful attempt clears the key.
    """

    def __init__(self, max_attempts: int = MAX_LOGIN_ATTEMPTS,
                 lockout: int = LOGIN_LOCKOUT_SECONDS,
                 window: int = LOGIN_ATTEMPT_WINDOW):
        self._max_attempts = max_attempts
        self._lockout = lockout
        self._window = window
        self._lock = threading.Lock()
        # key -> {"fails": [timestamps], "locked_until": float}
        self._state = {}

    def is_locked(self, key: str) -> int:
        """Return remaining lockout seconds for key (0 if not locked)."""
        with self._lock:
            entry = self._state.get(key)
            if not entry:
                return 0
            remaining = entry.get("locked_until", 0) - time.time()
            return int(remaining) if remaining > 0 else 0

    def register_failure(self, key: str) -> int:
        """Record a failed attempt. Returns remaining attempts before lockout
        (0 means the key is now locked out)."""
        now = time.time()
        with self._lock:
            entry = self._state.setdefault(key, {"fails": [], "locked_until": 0})

            # Already locked: keep it locked, no remaining attempts.
            if entry["locked_until"] > now:
                return 0

            # Drop failures outside the sliding window.
            entry["fails"] = [t for t in entry["fails"] if now - t < self._window]
            entry["fails"].append(now)

            if len(entry["fails"]) >= self._max_attempts:
                entry["locked_until"] = now + self._lockout
                entry["fails"] = []
                return 0

            return self._max_attempts - len(entry["fails"])

    def reset(self, key: str):
        """Clear all failure state for a key (call on successful auth)."""
        with self._lock:
            self._state.pop(key, None)
