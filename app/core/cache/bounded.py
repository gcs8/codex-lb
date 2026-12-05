from __future__ import annotations

import time
from collections import OrderedDict


class ExpiringEntries[K, V](OrderedDict[K, tuple[V, float]]):
    """Fixed TTL keeps expiration order identical to insertion order."""

    def __init__(self, max_entries: int) -> None:
        super().__init__()
        if max_entries <= 0:
            raise ValueError("max_entries must be positive")
        self._limit = max_entries

    def lookup(self, key: K) -> tuple[V, float] | None:
        entry = self.get(key)
        if entry is not None and time.monotonic() >= entry[1]:
            del self[key]
            return None
        return entry

    def store(self, key: K, value: V, ttl_seconds: float) -> None:
        now = time.monotonic()
        while self and next(iter(self.values()))[1] <= now:
            self.popitem(last=False)
        self[key] = (value, now + ttl_seconds)
        self.move_to_end(key)
        if len(self) > self._limit:
            self.popitem(last=False)
