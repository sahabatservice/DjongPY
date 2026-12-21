"""Universal database adapter registry supporting built-in and custom external drivers."""

from __future__ import annotations

from typing import Any, Callable
from urllib.parse import urlparse

from djongpy.batteries.db import DjongDB
from djongpy.batteries.sqlite import DjongSQLite

_CUSTOM_DRIVERS: dict[str, Callable[[str, dict[str, Any]], Any]] = {}


def register_db_driver(scheme: str, factory: Callable[[str, dict[str, Any]], Any]) -> None:
    """Registers a custom database URI scheme (e.g., `postgres`, `mysql`, `redis`, `mongodb`)."""
    _CUSTOM_DRIVERS[scheme.lower().rstrip(":")] = factory


def connect_database(uri: str, options: dict[str, Any] | None = None) -> Any:
    """Connects to a database using a standard URI (`sqlite://`, `memory://`, `json://`, or custom)."""
    opts = options or {}
    parsed = urlparse(uri)
    scheme = parsed.scheme.lower()

    if scheme == "memory":
        return DjongSQLite(":memory:")

    if scheme == "sqlite":
        path = uri[len("sqlite://"):]
        return DjongSQLite(path or ":memory:")

    if scheme == "json":
        path = uri[len("json://"):]
        return DjongDB(path or None)

    if scheme in _CUSTOM_DRIVERS:
        return _CUSTOM_DRIVERS[scheme](uri, opts)

    raise ValueError(
        f"Unsupported database scheme '{scheme}://'. "
        f"Register a custom driver with register_db_driver('{scheme}', factory) before calling connect_database()."
    )
