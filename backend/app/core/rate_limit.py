"""In-memory sliding-window counters (one API process, as the scheduler already requires).
Used for failed logins and assistant questions. Counters reset when the API restarts."""
import threading
import time
from collections import deque
from functools import lru_cache

from app.core.config import get_settings


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float):
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> deque:
        q = self._hits.setdefault(key, deque())
        while q and now - q[0] >= self.window:
            q.popleft()
        return q

    def retry_after(self, key: str) -> int:
        """Seconds until another hit is allowed; 0 if allowed now."""
        now = time.monotonic()
        with self._lock:
            q = self._recent(key, now)
            if len(q) < self.limit:
                return 0
            return max(1, int(self.window - (now - q[0])) + 1)

    def hit(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            self._recent(key, now).append(now)
            if len(self._hits) > 10_000:  # forget idle keys so memory stays bounded
                for k in [k for k, q in self._hits.items() if not q or now - q[-1] >= self.window]:
                    del self._hits[k]

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


@lru_cache
def login_limiter() -> SlidingWindowLimiter:
    s = get_settings()
    return SlidingWindowLimiter(s.LOGIN_MAX_FAILED_ATTEMPTS, s.LOGIN_LOCKOUT_MINUTES * 60)


@lru_cache
def assistant_limiter() -> SlidingWindowLimiter:
    return SlidingWindowLimiter(get_settings().ASSISTANT_MAX_QUESTIONS_PER_HOUR, 3600)
