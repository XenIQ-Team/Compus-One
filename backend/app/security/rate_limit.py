"""Thread-safe in-memory sliding-window rate limiter for LAN endpoint abuse protection."""

from __future__ import annotations

import math
import threading
import time
from collections import deque


class InMemorySlidingWindowRateLimiter:
    """Bounded per-key sliding-window rate limiter with automatic stale bucket pruning."""

    def __init__(self, max_keys: int = 4096) -> None:
        self._max_keys = max(64, max_keys)
        self._lock = threading.Lock()
        self._buckets: dict[tuple[str, str], deque[float]] = {}

    def check(
        self,
        bucket: str,
        key: str,
        *,
        limit: int,
        window_seconds: float = 60.0,
    ) -> tuple[bool, int]:
        """Record an attempt if permitted; returns (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds
        composite = (bucket, key)

        with self._lock:
            if len(self._buckets) >= self._max_keys and composite not in self._buckets:
                self._prune_expired(cutoff)
                if len(self._buckets) >= self._max_keys:
                    oldest_key = next(iter(self._buckets))
                    self._buckets.pop(oldest_key, None)

            dq = self._buckets.setdefault(composite, deque())
            while dq and dq[0] <= cutoff:
                dq.popleft()

            if len(dq) >= limit:
                retry_after = max(1, math.ceil((dq[0] + window_seconds) - now))
                return False, retry_after

            dq.append(now)
            return True, 0

    def _prune_expired(self, cutoff: float) -> None:
        stale = [k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff]
        for k in stale:
            self._buckets.pop(k, None)

    def clear(self) -> None:
        with self._lock:
            self._buckets.clear()
