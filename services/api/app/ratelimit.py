"""A per-user limit on how often something may happen. In memory, per process."""

import threading
import time
from collections import deque
from collections.abc import Hashable


class RateLimiter:
    """At most `limit` calls per user in any `window` seconds."""

    def __init__(self, limit: int, window: float = 60.0, clock=time.monotonic):
        self._limit, self._window, self._clock = limit, window, clock
        self._calls: dict[Hashable, deque[float]] = {}
        self._lock = threading.Lock()
        self._swept = clock()

    def allow(self, user_id: Hashable) -> bool:
        now = self._clock()
        with self._lock:
            if now - self._swept >= self._window:  # forget users who went quiet
                self._calls = {
                    user: calls
                    for user, calls in self._calls.items()
                    if calls and now - calls[-1] < self._window
                }
                self._swept = now
            calls = self._calls.setdefault(user_id, deque())
            while calls and now - calls[0] >= self._window:
                calls.popleft()
            if len(calls) >= self._limit:
                return False
            calls.append(now)
            return True
