"""Token-bucket rate limiter, one bucket per API key."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass


@dataclass
class _Bucket:
    tokens: float
    last_refill: float


class TokenBucketRateLimiter:
    """Thread-safe token bucket. capacity tokens, refilled at refill_rate tokens/second."""

    def __init__(self, capacity: int, refill_rate: float):
        self.capacity = capacity
        self.refill_rate = refill_rate
        self._buckets: dict[str, _Bucket] = {}
        self._lock = threading.Lock()

    def _get_bucket(self, key: str, now: float) -> _Bucket:
        bucket = self._buckets.get(key)
        if bucket is None:
            bucket = _Bucket(tokens=float(self.capacity), last_refill=now)
            self._buckets[key] = bucket
        return bucket

    def allow(self, key: str) -> bool:
        """Returns True and consumes one token if available, else False.

        The whole check-and-consume happens under a single lock so concurrent
        requests for the same key cannot both read a stale token count and
        both get admitted when only one should be.
        """
        now = time.monotonic()
        with self._lock:
            bucket = self._get_bucket(key, now)
            elapsed = now - bucket.last_refill
            bucket.tokens = min(self.capacity, bucket.tokens + elapsed * self.refill_rate)
            bucket.last_refill = now
            if bucket.tokens >= 1.0:
                bucket.tokens -= 1.0
                return True
            return False

    def tokens_remaining(self, key: str) -> float:
        with self._lock:
            bucket = self._buckets.get(key)
            return float(self.capacity) if bucket is None else bucket.tokens
