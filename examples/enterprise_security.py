"""DjongPY Example: Enterprise Security.

Demonstrates zero-dependency security primitives built into DjongPY:
- Strict HTTP security headers with per-request CSP nonce and HSTS (`secure_headers`)
- Outbound URL SSRF validation (`is_safe_external_url`)
- Authentication with brute-force login lockout and token revocation (`DjongAuth`)
- Structured request logging with automatic secret redaction (`logger` + `redact_secrets`)

Run:
    python examples/enterprise_security.py
"""

from __future__ import annotations

import os
from typing import Any

from djongpy import (
    DjongAuth,
    create_app,
    is_safe_external_url,
    logger,
    redact_secrets,
    s,
    secure_headers,
)

# Disable default auto_security so we can explicitly apply CSP nonce + HSTS headers.
app = create_app(
    name="DjongPY Enterprise Security Example",
    auto_security=False,
)

# Dedicated DjongAuth instance configured with tight brute-force lockout parameters for demo use.
auth = DjongAuth(
    secret=os.environ.get("DJONG_SECRET", "dev-enterprise-security-secret-change-me"),
    max_attempts=3,
    lockout_seconds=60,
)

# In-memory audit log storing redacted request entries for inspection.
AUDIT_LOG: list[dict[str, Any]] = []


def _record_audit(entry: dict[str, Any]) -> None:
    """Stores redacted request logs in memory and prints a compact summary line."""
    safe_entry = redact_secrets(entry)
    AUDIT_LOG.append(safe_entry)
    if len(AUDIT_LOG) > 50:
        AUDIT_LOG.pop(0)
    print(
        f"[Audit] {safe_entry['method']} {safe_entry['path']} -> "
        f"{safe_entry['status']} ({safe_entry['duration_ms']}ms)"
    )


# 1. Apply strict security headers (per-request CSP nonce + 1-year HSTS).
app.use(secure_headers(csp=True, hsts=True))

# 2. Apply structured request logger with automatic secret redaction for headers and extra metadata.
app.use(
    logger(
        sink=_record_audit,
        include_headers=True,
        extra=lambda ctx: {
            "client_ip": ctx.client_ip,
            "csp_nonce_present": "csp_nonce" in ctx.state,
        },
    )
)

# Seed a demo user using DjongAuth's stdlib scrypt password hashing.
USERS: dict[str, dict[str, str]] = {
    "admin@example.com": {
        "id": "usr_admin_1",
        "email": "admin@example.com",
        "role": "admin",
        "password_hash": auth.hash_password("StrongPass!2026"),
    }
}

LOGIN_SCHEMA = s.object(
    {
        "email": s.string().email(),
        "password": s.string().nonempty(),
    }
)

SSRF_SCHEMA = s.object(
    {
        "url": s.string().nonempty(),
    }
)


def _extract_bearer_token(ctx: Any) -> str | None:
    """Extracts a Bearer token from the request Authorization header."""
    header = str(ctx.headers.get("authorization", ""))
    if not header.startswith("Bearer "):
        return None
    token = header[len("Bearer ") :].strip()
    return token or None


@app.get("/")
def index(ctx: Any) -> None:
    """Returns service metadata, active CSP nonce, and available security endpoints."""
    ctx.json(
        {
            "ok": True,
            "service": app.name,
            "csp_nonce": ctx.state.get("csp_nonce"),
            "endpoints": {
                "login": "POST /api/auth/login",
                "me": "GET /api/auth/me",
                "logout": "POST /api/auth/logout",
                "ssrf_check": "POST /api/ssrf-check",
                "redact_preview": "POST /api/security/redact-preview",
                "audit_log": "GET /api/security/audit-log",
            },
        }
    )


@app.post("/api/auth/login")
def login(ctx: Any) -> None:
    """Authenticates a user with brute-force lockout protection."""
    payload = LOGIN_SCHEMA.parse(ctx.body or {})
    email = payload["email"].lower()
    password = payload["password"]

    if auth.is_locked_out(email):
        ctx.json(
            {
                "ok": False,
                "error": "Account temporarily locked due to repeated failed login attempts.",
            },
            429,
        )
        return

    user = USERS.get(email)
    if not user or not auth.verify_password(password, user["password_hash"]):
        attempts = auth.record_failed_login(email)
        locked = auth.is_locked_out(email)
        status = 429 if locked else 401
        ctx.json(
            {
                "ok": False,
                "error": "Too many failed attempts; account locked." if locked else "Invalid credentials.",
                "attempts": attempts,
                "locked": locked,
            },
            status,
        )
        return

    # Clear failed attempt history after a valid login.
    auth.reset_login_attempts(email)
    token = auth.sign_token(
        {"sub": user["id"], "email": user["email"], "role": user["role"]},
        ttl_seconds=3600,
    )
    ctx.json(
        {
            "ok": True,
            "token": token,
            "user": {"id": user["id"], "email": user["email"], "role": user["role"]},
        }
    )


@app.get("/api/auth/me")
def me(ctx: Any) -> None:
    """Validates the Bearer token and returns the authenticated identity."""
    token = _extract_bearer_token(ctx)
    claims = auth.verify_token(token) if token else None
    if not claims:
        ctx.json({"ok": False, "error": "Unauthorized or revoked token."}, 401)
        return

    ctx.json(
        {
            "ok": True,
            "user": {
                "id": claims.get("sub"),
                "email": claims.get("email"),
                "role": claims.get("role"),
                "jti": claims.get("jti"),
            },
        }
    )


@app.post("/api/auth/logout")
def logout(ctx: Any) -> None:
    """Revokes the active Bearer token so subsequent requests using it are rejected."""
    token = _extract_bearer_token(ctx)
    if not token:
        ctx.json({"ok": False, "error": "Missing Bearer token."}, 400)
        return

    if not auth.revoke_token(token):
        ctx.json({"ok": False, "error": "Invalid or already expired token."}, 400)
        return

    ctx.json({"ok": True, "message": "Token revoked successfully."})


@app.post("/api/ssrf-check")
def ssrf_check(ctx: Any) -> None:
    """Validates whether an outbound destination URL is safe against SSRF attacks."""
    payload = SSRF_SCHEMA.parse(ctx.body or {})
    target_url = payload["url"]
    safe = is_safe_external_url(target_url)

    if not safe:
        ctx.json(
            {
                "ok": False,
                "url": target_url,
                "safe": False,
                "error": "Blocked by SSRF guard: private, loopback, metadata, or non-HTTP(S) URL.",
            },
            400,
        )
        return

    ctx.json(
        {
            "ok": True,
            "url": target_url,
            "safe": True,
            "message": "URL passed SSRF validation.",
        }
    )


@app.post("/api/security/redact-preview")
def redact_preview(ctx: Any) -> None:
    """Demonstrates explicit secret redaction on arbitrary JSON payloads."""
    sanitized = redact_secrets(ctx.body or {})
    ctx.json({"ok": True, "redacted": sanitized})


@app.get("/api/security/audit-log")
def get_audit_log(ctx: Any) -> None:
    """Returns recent redacted request log entries."""
    ctx.json({"ok": True, "count": len(AUDIT_LOG), "entries": AUDIT_LOG})


if __name__ == "__main__":
    print("[DjongPY] Demo credentials: admin@example.com / StrongPass!2026")
    app.listen(int(os.environ.get("PORT", "8000")))
