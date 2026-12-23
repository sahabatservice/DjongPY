"""Built-in pluggable default plugins (`security`, `rate_limit`, `cors`, `logger`)."""

from __future__ import annotations

from typing import Any

from djongpy.batteries.security import cors, logger, rate_limit, secure_headers


def security_plugin(extra_headers: dict[str, str] | None = None) -> dict[str, Any]:
    """Creates the built-in OWASP security headers plugin."""
    return {
        "name": "djong:security",
        "version": "0.1.0",
        "setup": lambda app: app.use(secure_headers(extra_headers), plugin_name="djong:security"),
    }


def rate_limit_plugin(window_seconds: int = 60, max_requests: int = 100) -> dict[str, Any]:
    """Creates the built-in sliding-window rate limiter plugin."""
    return {
        "name": "djong:rate-limit",
        "version": "0.1.0",
        "setup": lambda app: app.use(
            rate_limit(window_seconds=window_seconds, max_requests=max_requests),
            plugin_name="djong:rate-limit",
        ),
    }


def cors_plugin(origin: str = "*") -> dict[str, Any]:
    """Creates the built-in CORS middleware plugin."""
    return {
        "name": "djong:cors",
        "version": "0.1.0",
        "setup": lambda app: app.use(cors(origin=origin), plugin_name="djong:cors"),
    }


def logger_plugin() -> dict[str, Any]:
    """Creates the built-in structured request logger plugin."""
    return {
        "name": "djong:logger",
        "version": "0.1.0",
        "setup": lambda app: app.use(logger(), plugin_name="djong:logger"),
    }


def apply_default_plugins(app: Any, options: dict[str, Any] | None = None) -> Any:
    """Installs default pluggable middlewares on `app`."""
    opts = options or {}
    if opts.get("security", True):
        app.plugin(security_plugin())
    if opts.get("rate_limit", True):
        app.plugin(rate_limit_plugin())
    if opts.get("cors", False):
        app.plugin(cors_plugin())
    if opts.get("logger", False):
        app.plugin(logger_plugin())
    return app
