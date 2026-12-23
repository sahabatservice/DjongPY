"""Wildcard event bus (`DjongEvents`), RBAC (`create_rbac`), CSV/NDJSON export, TOTP, and `.env` loader."""

from __future__ import annotations

import base64
import csv
import fnmatch
import hashlib
import hmac
import io
import json
import os
import struct
import time
from pathlib import Path
from typing import Any, Callable


class DjongEvents:
    """In-process pub/sub event bus supporting wildcard patterns (e.g., `user.*`)."""

    def __init__(self) -> None:
        """Initializes an empty event bus."""
        self._listeners: list[tuple[str, Callable[[str, Any], None]]] = []

    def on(self, pattern: str, callback: Callable[[str, Any], None]) -> Callable[[], None]:
        """Registers `callback` for events matching `pattern` and returns an unsubscribe function."""
        entry = (pattern, callback)
        self._listeners.append(entry)

        def off() -> None:
            """Unregisters the associated event listener."""
            if entry in self._listeners:
                self._listeners.remove(entry)

        return off

    def emit(self, event: str, payload: Any = None) -> int:
        """Dispatches `event` with `payload` to matching listeners and returns the invocation count."""
        count = 0
        for pattern, cb in list(self._listeners):
            if fnmatch.fnmatch(event, pattern):
                cb(event, payload)
                count += 1
        return count


def create_rbac(roles: dict[str, list[str]]) -> dict[str, Any]:
    """Creates a role-based access control helper and middleware factory."""

    def can(role: str, permission: str) -> bool:
        """Returns `True` if `role` has `permission` or a wildcard (`*`) grant."""
        perms = roles.get(role, [])
        return "*" in perms or permission in perms

    def require(permission: str) -> Callable[..., Any]:
        """Creates middleware that enforces `permission` against `ctx.user['role']`."""
        async def middleware(ctx: Any, next_fn: Callable[[], Any]) -> None:
            """Checks user permission and returns 403 Forbidden if unauthorized."""
            role = (ctx.user or {}).get("role", "guest") if isinstance(ctx.user, dict) else "guest"
            if not can(role, permission):
                ctx.json({"ok": False, "error": f"Forbidden: missing permission '{permission}'"}, 403)
                return
            await next_fn()

        return middleware

    return {"can": can, "require": require}


def to_csv(rows: list[dict[str, Any]]) -> str:
    """Exports rows to RFC 4180 CSV with spreadsheet formula-injection neutralization."""
    if not rows:
        return ""
    fields = list(rows[0].keys())
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(fields)
    for row in rows:
        safe_row = []
        for f in fields:
            val = "" if row.get(f) is None else str(row.get(f))
            # Neutralize Excel/Sheets formula injection characters
            if val and val[0] in ("=", "+", "-", "@", "\t", "\r"):
                val = "'" + val
            safe_row.append(val)
        writer.writerow(safe_row)
    return buf.getvalue()


def to_ndjson(rows: list[dict[str, Any]]) -> str:
    """Exports rows to newline-delimited JSON."""
    return "\n".join(json.dumps(r) for r in rows) + ("\n" if rows else "")


def generate_totp(secret_b32: str, *, timestamp: int | None = None, step: int = 30, digits: int = 6) -> str:
    """Generates an RFC 6238 TOTP 2FA code using standard `hmac` + `hashlib`."""
    padded = secret_b32.upper().replace(" ", "")
    padded += "=" * (-len(padded) % 8)
    key = base64.b32decode(padded)
    counter = int((time.time() if timestamp is None else timestamp) // step)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (10**digits)
    return str(code).zfill(digits)


def verify_totp(secret_b32: str, token: str, *, window: int = 1, timestamp: int | None = None) -> bool:
    """Verifies a TOTP code within `+/- window` 30-second steps in constant time."""
    now = int(time.time() if timestamp is None else timestamp)
    for delta in range(-window, window + 1):
        expected = generate_totp(secret_b32, timestamp=now + delta * 30)
        if hmac.compare_digest(str(token).strip(), expected):
            return True
    return False


def load_env(path: str | Path = ".env") -> dict[str, str]:
    """Loads key=value pairs from a `.env` file into `os.environ` without overwriting existing vars."""
    file_path = Path(path)
    loaded: dict[str, str] = {}
    if not file_path.exists():
        return loaded
    for line in file_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, val = stripped.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        loaded[key] = val
        os.environ.setdefault(key, val)
    return loaded
