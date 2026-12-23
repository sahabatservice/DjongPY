"""TTL in-memory cache (`DjongCache`) with `get_or_set` and optional external store hook."""

from __future__ import annotations

import inspect
import time
from typing import Any, Callable


class DjongCache:
    """Lightweight TTL cache with bounded size and cache-aside `get_or_set`."""

    def __init__(self, default_ttl: float = 60.0, max_entries: int = 5000) -> None:
        """Initializes the cache with a default TTL in seconds and maximum entry capacity."""
        self.default_ttl = default_ttl
        self.max_entries = max_entries
        self._store: dict[str, tuple[Any, float]] = {}

    def set(self, key: str, value: Any, ttl: float | None = None) -> None:
        """Stores `value` under `key` with an optional custom `ttl`, evicting entries if full."""
        if len(self._store) >= self.max_entries:
            self.purge_expired()
            if len(self._store) >= self.max_entries:
                self._store.pop(next(iter(self._store)))
        expires_at = time.monotonic() + (self.default_ttl if ttl is None else ttl)
        self._store[key] = (value, expires_at)

    def get(self, key: str, default: Any = None) -> Any:
        """Returns the cached value for `key`, or `default` if missing or expired."""
        entry = self._store.get(key)
        if not entry:
            return default
        value, expires_at = entry
        if time.monotonic() >= expires_at:
            self._store.pop(key, None)
            return default
        return value

    def delete(self, key: str) -> bool:
        """Removes `key` from the cache and returns `True` if it existed."""
        return self._store.pop(key, None) is not None

    def clear(self) -> None:
        """Removes all entries from the cache."""
        self._store.clear()

    def purge_expired(self) -> int:
        """Evicts all expired entries and returns the number of keys removed."""
        now = time.monotonic()
        expired = [k for k, (_, exp) in self._store.items() if now >= exp]
        for k in expired:
            self._store.pop(k, None)
        return len(expired)

    async def get_or_set(self, key: str, factory: Callable[[], Any], ttl: float | None = None) -> Any:
        """Returns a cached value or invokes `factory` (sync or async) to compute and cache it."""
        cached = self.get(key)
        if cached is not None:
            return cached
        val = factory()
        if inspect.isawaitable(val):
            val = await val
        self.set(key, val, ttl=ttl)
        return val
