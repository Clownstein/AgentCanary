import time
from threading import Lock

import redis

from ..config import get_settings


class RateLimiter:
    def __init__(self) -> None:
        self._memory: dict[str, tuple[int, int]] = {}
        self._lock = Lock()
        self._redis = None
        try:
            client = redis.Redis.from_url(
                get_settings().redis_url,
                socket_connect_timeout=0.15,
                socket_timeout=0.15,
            )
            client.ping()
            self._redis = client
        except Exception:
            self._redis = None

    def hit(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        if limit <= 0:
            return True, 0
        if self._redis is not None:
            try:
                redis_key = f"agentcanary:rate:{key}"
                count = self._redis.incr(redis_key)
                if count == 1:
                    self._redis.expire(redis_key, window_seconds)
                return count <= limit, max(0, limit - count)
            except Exception:
                pass
        now = int(time.time())
        window = now // window_seconds
        composite = f"{key}:{window}"
        with self._lock:
            count, existing_window = self._memory.get(composite, (0, window))
            count += 1
            self._memory[composite] = (count, existing_window)
            if len(self._memory) > 10_000:
                self._memory.clear()
        return count <= limit, max(0, limit - count)


rate_limiter = RateLimiter()
