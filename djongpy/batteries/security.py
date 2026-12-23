"""Built-in defense-in-depth HTTP middlewares and security helpers: headers, SSRF guard, secret redaction, CSRF, rate limit, CORS, and logger."""

from __future__ import annotations

import ipaddress
import re
import secrets
import socket
import time
from typing import Any, Callable
from urllib.parse import urlparse

_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "secret",
        "token",
        "authorization",
        "cookie",
        "set-cookie",
        "api_key",
        "apikey",
        "x-api-key",
    }
)
_SENSITIVE_KEY_TOKENS = frozenset({"password", "secret", "token", "apikey"})


def _is_blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Returns True if the IP address is loopback, private, link-local, reserved, multicast, or unspecified."""
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        if _is_blocked_ip(ip.ipv4_mapped):
            return True
    return (
        ip.is_loopback
        or ip.is_private
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def is_safe_external_url(url: str) -> bool:
    """Validates that `url` targets a public HTTP(S) endpoint, guarding against SSRF.

    Allows only `http` and `https` schemes and rejects `localhost`, `*.local`,
    loopback, private, link-local (including cloud metadata `169.254.169.254`),
    reserved, multicast, and unspecified IP addresses.
    """
    if not isinstance(url, str) or not url.strip():
        return False
    stripped = url.strip()
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in stripped):
        return False
    try:
        parsed = urlparse(stripped)
    except Exception:
        return False

    if parsed.scheme.lower() not in ("http", "https"):
        return False

    hostname = parsed.hostname
    if not hostname:
        return False

    host = hostname.lower().rstrip(".")
    if (
        not host
        or host == "localhost"
        or host.endswith(".localhost")
        or host.endswith(".local")
        or host == "metadata.google.internal"
    ):
        return False

    # Reject decimal-encoded IPv4 addresses (e.g. http://2130706433)
    if host.isdigit():
        try:
            ip_int = ipaddress.IPv4Address(int(host))
        except ValueError:
            return False
        return not _is_blocked_ip(ip_int)

    # Reject hex/octal/shorthand IPv4 encodings (e.g. 0x7f000001, 0177.0.0.1, 127.1)
    try:
        packed_v4 = socket.inet_aton(host)
        return not _is_blocked_ip(ipaddress.IPv4Address(packed_v4))
    except OSError:
        pass

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        # Hostname is a domain name (not an IP literal)
        return True

    return not _is_blocked_ip(ip)


def _is_sensitive_key(key: Any) -> bool:
    """Checks whether a mapping key represents a credential or secret."""
    normalized = str(key).strip().lower()
    if normalized in _SENSITIVE_KEYS:
        return True
    parts = re.split(r"[-_]", normalized)
    return any(part in _SENSITIVE_KEY_TOKENS for part in parts)


def redact_secrets(value: Any) -> Any:
    """Recursively replaces sensitive keys in dicts/lists/tuples with `"[REDACTED]"`."""
    if isinstance(value, dict):
        return {
            k: "[REDACTED]" if _is_sensitive_key(k) else redact_secrets(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact_secrets(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_secrets(item) for item in value)
    return value


def secure_headers(
    extra: dict[str, str] | None = None,
    *,
    csp: str | bool | None = None,
    hsts: bool = False,
) -> Callable[..., Any]:
    """Applies baseline OWASP HTTP security headers to every response.

    Optional `csp` accepts a policy string or `True` (generating a per-request
    `ctx.state["csp_nonce"]` and a strict `Content-Security-Policy` header).
    Optional `hsts=True` adds `Strict-Transport-Security: max-age=31536000; includeSubDomains`.
    """
    headers = {
        "x-content-type-options": "nosniff",
        "x-frame-options": "DENY",
        "referrer-policy": "strict-origin-when-cross-origin",
        "cross-origin-opener-policy": "same-origin",
    }
    if hsts:
        headers["strict-transport-security"] = "max-age=31536000; includeSubDomains"
    if isinstance(csp, str) and csp and "{nonce}" not in csp:
        headers["content-security-policy"] = csp
    if extra:
        headers.update(extra)

    async def middleware(ctx: Any, next_fn: Callable[[], Any]) -> None:
        """Injects configured security headers and optional CSP nonce onto the response."""
        nonce: str | None = None
        if csp is True or (isinstance(csp, str) and "{nonce}" in csp):
            nonce = secrets.token_urlsafe(16)
            ctx.state["csp_nonce"] = nonce

        await next_fn()

        for k, v in headers.items():
            ctx.res_headers.setdefault(k, v)

        if csp is True and nonce is not None:
            policy = f"default-src 'self'; script-src 'self' 'nonce-{nonce}'; object-src 'none'; base-uri 'self'"
            ctx.res_headers.setdefault("content-security-policy", policy)
        elif isinstance(csp, str) and "{nonce}" in csp and nonce is not None:
            ctx.res_headers.setdefault("content-security-policy", csp.replace("{nonce}", nonce))

    return middleware


def csrf_protection(allowed_origins: list[str] | None = None) -> Callable[..., Any]:
    """Blocks cross-site state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`)."""
    safe_methods = {"GET", "HEAD", "OPTIONS"}
    allow_set = set(allowed_origins or [])

    async def middleware(ctx: Any, next_fn: Callable[[], Any]) -> None:
        """Rejects unsafe cross-origin state-changing requests with 403 Forbidden."""
        if ctx.method not in safe_methods:
            origin = ctx.headers.get("origin")
            host = ctx.headers.get("host", "")
            if origin:
                origin_host = urlparse(origin).netloc
                if origin not in allow_set and origin_host != host:
                    ctx.json({"ok": False, "error": "CSRF origin mismatch"}, 403)
                    return
        await next_fn()

    return middleware


def rate_limit(
    *,
    window_seconds: int = 60,
    max_requests: int = 100,
    trust_proxy: bool = False,
    max_entries: int = 10000,
) -> Callable[..., Any]:
    """In-memory sliding-window rate limiter with bounded memory eviction."""
    buckets: dict[str, tuple[int, float]] = {}

    async def middleware(ctx: Any, next_fn: Callable[[], Any]) -> None:
        """Tracks per-client request counts and rejects excess traffic with 429 Too Many Requests."""
        ip = ctx.headers.get("x-forwarded-for", "").split(",")[0].strip() if trust_proxy else ""
        key = ip or ctx.client_ip or "local"
        now = time.monotonic()

        if len(buckets) >= max_entries:
            expired = [k for k, (_, reset) in buckets.items() if reset <= now]
            for k in expired:
                buckets.pop(k, None)
            if len(buckets) >= max_entries:
                buckets.clear()

        count, reset_at = buckets.get(key, (0, now + window_seconds))
        if now >= reset_at:
            count, reset_at = 0, now + window_seconds
        count += 1
        buckets[key] = (count, reset_at)

        ctx.res_headers["x-ratelimit-limit"] = str(max_requests)
        ctx.res_headers["x-ratelimit-remaining"] = str(max(0, max_requests - count))

        if count > max_requests:
            ctx.json({"ok": False, "error": "Too many requests"}, 429)
            return

        await next_fn()

    return middleware


def cors(
    *,
    origin: str = "*",
    methods: str = "GET,POST,PUT,PATCH,DELETE,OPTIONS",
    headers: str = "Content-Type,Authorization",
) -> Callable[..., Any]:
    """Adds CORS headers and handles `OPTIONS` preflight requests."""

    async def middleware(ctx: Any, next_fn: Callable[[], Any]) -> None:
        """Sets CORS response headers and short-circuits OPTIONS preflight requests."""
        ctx.res_headers["access-control-allow-origin"] = origin
        ctx.res_headers["access-control-allow-methods"] = methods
        ctx.res_headers["access-control-allow-headers"] = headers
        if ctx.method == "OPTIONS":
            ctx.status = 204
            ctx.res_body = b""
            ctx._sent = True
            return
        await next_fn()

    return middleware


def logger(
    sink: Callable[[dict[str, Any]], None] | None = None,
    *,
    include_headers: bool = False,
    extra: Callable[[Any], dict[str, Any]] | dict[str, Any] | None = None,
) -> Callable[..., Any]:
    """Structured request logger middleware with automatic secret redaction for headers and extra data."""

    async def middleware(ctx: Any, next_fn: Callable[[], Any]) -> None:
        """Measures request duration and emits a secret-redacted structured log entry."""
        start = time.perf_counter()
        await next_fn()
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        entry: dict[str, Any] = {
            "method": ctx.method,
            "path": ctx.path,
            "status": ctx.status,
            "duration_ms": duration_ms,
        }
        if include_headers:
            entry["headers"] = redact_secrets(dict(ctx.headers))
        if extra is not None:
            extra_data = extra(ctx) if callable(extra) else extra
            if isinstance(extra_data, dict):
                entry["extra"] = redact_secrets(extra_data)
        if isinstance(ctx.state.get("log_extra"), dict):
            entry["log_extra"] = redact_secrets(ctx.state["log_extra"])

        safe_entry = redact_secrets(entry)
        if sink:
            sink(safe_entry)
        else:
            print(f"[DjongPY] {safe_entry['method']} {safe_entry['path']} -> {safe_entry['status']} ({duration_ms}ms)")

    return middleware
