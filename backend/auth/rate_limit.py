from hashlib import sha256
from hmac import digest
from math import ceil
from secrets import token_bytes
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request


class RateLimits:
    def __init__(self, capacity: int = 4096):
        self.capacity = capacity
        self.buckets: dict[tuple[str, str], tuple[float, int]] = {}
        self.sweep_at = 0.0
        self.lock = Lock()
        self.key = token_bytes(32)

    def identity(self, email: str) -> str:
        return digest(self.key, email.encode("utf-8"), sha256).hex()

    def take(self, scope: str, key: str, limit: int, window: int) -> int:
        now = monotonic()
        bucket = (scope, key)
        with self.lock:
            if now >= self.sweep_at:
                self.buckets = {key: value for key, value in self.buckets.items() if value[0] > now}
                self.sweep_at = now + 10
            deadline, used = self.buckets.get(bucket, (now + window, 0))
            if deadline <= now:
                deadline, used = now + window, 0
            if used >= limit:
                return max(1, ceil(deadline - now))
            if bucket not in self.buckets and len(self.buckets) >= self.capacity:
                return 10
            self.buckets[bucket] = (deadline, used + 1)
            return 0


def throttle(scope: str, limit: int, window: int):
    def check(request: Request):
        key = request.client.host if request.client else "unknown"
        retry = request.app.state.auth.limits.take(scope, key, limit, window)
        if retry:
            raise HTTPException(429, "Too many requests. Try again shortly.", headers={"Retry-After": str(retry)})

    return check
