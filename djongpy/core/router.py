"""Segment-based HTTP router supporting static, dynamic (`:id`), and wildcard (`*`) paths."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class RouteEntry:
    """Registered route definition."""

    method: str
    pattern: str
    segments: list[str]
    handler: Callable[..., Any]
    middlewares: list[Callable[..., Any]] = field(default_factory=list)


class Router:
    """Fast, zero-dependency segment router."""

    def __init__(self) -> None:
        """Initializes an empty route table."""
        self.routes: list[RouteEntry] = []

    def add(
        self,
        method: str,
        pattern: str,
        handler: Callable[..., Any],
        middlewares: list[Callable[..., Any]] | None = None,
    ) -> RouteEntry:
        """Registers an HTTP route for `method` and `pattern`."""
        normalized = "/" + pattern.strip("/") if pattern != "/" else "/"
        segments = [] if normalized == "/" else normalized.strip("/").split("/")
        entry = RouteEntry(
            method=method.upper(),
            pattern=normalized,
            segments=segments,
            handler=handler,
            middlewares=list(middlewares or []),
        )
        self.routes.append(entry)
        return entry

    def match(self, method: str, pathname: str) -> tuple[RouteEntry, dict[str, str]] | None:
        """Finds the first matching route and extracts path parameters."""
        target_method = method.upper()
        clean = "/" + pathname.strip("/") if pathname != "/" else "/"
        parts = [] if clean == "/" else clean.strip("/").split("/")

        for route in self.routes:
            if route.method != target_method and route.method != "ALL":
                continue
            params: dict[str, str] = {}
            matched = True
            for idx, seg in enumerate(route.segments):
                if seg == "*":
                    params["*"] = "/".join(parts[idx:])
                    return route, params
                if idx >= len(parts):
                    matched = False
                    break
                if seg.startswith(":"):
                    params[seg[1:]] = parts[idx]
                elif seg != parts[idx]:
                    matched = False
                    break
            if matched and len(parts) == len(route.segments):
                return route, params
        return None
