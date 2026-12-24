"""Per-session in-flight request tracking.

Counts concurrent requests per research session so telemetry can distinguish
sequential browsing from the parallel attack-path exploration seen in agentic
tooling. Uses Redis when available and falls back to a process-local counter,
mirroring the rate limiter's pattern.
"""

import threading
from uuid import UUID

import redis

from ..config import get_settings


class InFlightTracker:
    def __init__(self) -> None:
        self._memory: dict[UUID, int] = {}
        self._lock = threading.Lock()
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

    def _key(self, session_id: UUID) -> str:
        return f"agentcanary:inflight:{session_id}"

    def enter(self, session_id: UUID) -> int:
        if self._redis is not None:
            try:
                count = self._redis.incr(self._key(session_id))
                self._redis.expire(self._key(session_id), 300)
                return int(count)
            except Exception:
                pass
        with self._lock:
            count = self._memory.get(session_id, 0) + 1
            self._memory[session_id] = count
            return count

    def exit(self, session_id: UUID) -> None:
        if self._redis is not None:
            try:
                count = self._redis.decr(self._key(session_id))
                if count <= 0:
                    self._redis.delete(self._key(session_id))
                return
            except Exception:
                pass
        with self._lock:
            count = self._memory.get(session_id, 1) - 1
            if count <= 0:
                self._memory.pop(session_id, None)
            else:
                self._memory[session_id] = count


inflight_tracker = InFlightTracker()
