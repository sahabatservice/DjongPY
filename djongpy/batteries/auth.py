"""Password hashing (`scrypt`), HMAC-SHA256 signed session tokens, and safe cookie helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any


class DjongAuth:
    """Zero-dependency authentication helper using Python's standard `hashlib` and `hmac`."""

    def __init__(
        self,
        secret: str | None = None,
        *,
        max_attempts: int = 5,
        lockout_seconds: int = 900,
    ) -> None:
        """Initializes the auth helper with a signing secret and brute-force lockout limits."""
        self.secret = (secret or secrets.token_hex(32)).encode("utf-8")
        self.max_attempts = max_attempts
        self.lockout_seconds = lockout_seconds
        self._revoked_jtis: set[str] = set()
        self._login_attempts: dict[str, tuple[int, float]] = {}

    def hash_password(self, password: str) -> str:
        """Hashes `password` with a random 16-byte salt using `hashlib.scrypt`."""
        salt = secrets.token_bytes(16)
        derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
        return f"scrypt${salt.hex()}${derived.hex()}"

    def verify_password(self, password: str, stored_hash: str) -> bool:
        """Verifies `password` in constant time against a stored `scrypt$...` hash."""
        try:
            algo, salt_hex, key_hex = stored_hash.split("$")
            if algo != "scrypt":
                return False
            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(key_hex)
            actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=len(expected))
            return hmac.compare_digest(actual, expected)
        except Exception:
            return False

    def sign_token(self, payload: dict[str, Any], ttl_seconds: int = 86400) -> str:
        """Signs a JSON payload with HMAC-SHA256, an auto-generated `jti`, and an expiration timestamp."""
        jti = payload.get("jti") or secrets.token_urlsafe(16)
        body = {**payload, "jti": jti, "exp": int(time.time()) + ttl_seconds}
        raw = base64.urlsafe_b64encode(json.dumps(body, separators=(",", ":")).encode("utf-8")).rstrip(b"=")
        sig = base64.urlsafe_b64encode(hmac.new(self.secret, raw, hashlib.sha256).digest()).rstrip(b"=")
        return f"{raw.decode('ascii')}.{sig.decode('ascii')}"

    def verify_token(self, token: str) -> dict[str, Any] | None:
        """Verifies signature, expiration, and revocation status; returns payload dict or `None`."""
        try:
            raw_part, sig_part = token.split(".", 1)
            expected = base64.urlsafe_b64encode(
                hmac.new(self.secret, raw_part.encode("ascii"), hashlib.sha256).digest()
            ).rstrip(b"=").decode("ascii")
            if not hmac.compare_digest(sig_part, expected):
                return None
            padded = raw_part + "=" * (-len(raw_part) % 4)
            data = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
            if data.get("exp", 0) < int(time.time()):
                return None
            jti = data.get("jti")
            if jti and self.is_revoked(str(jti)):
                return None
            return data
        except Exception:
            return None

    def revoke_token(self, token_or_jti: str) -> bool:
        """Revokes a signed token (extracting its `jti`) or a raw `jti` identifier."""
        if not token_or_jti:
            return False
        if "." in token_or_jti:
            data = self.verify_token(token_or_jti)
            if not data or not data.get("jti"):
                return False
            self._revoked_jtis.add(str(data["jti"]))
            return True
        self._revoked_jtis.add(str(token_or_jti))
        return True

    def is_revoked(self, jti: str) -> bool:
        """Returns `True` if `jti` has been revoked."""
        return bool(jti) and str(jti) in self._revoked_jtis

    def record_failed_login(
        self,
        key: str,
        *,
        max_attempts: int | None = None,
        lockout_seconds: int | None = None,
    ) -> int:
        """Records a failed login attempt for `key` and locks it out once `max_attempts` is reached."""
        now = time.monotonic()
        limit = self.max_attempts if max_attempts is None else max_attempts
        duration = self.lockout_seconds if lockout_seconds is None else lockout_seconds

        count, locked_until = self._login_attempts.get(key, (0, 0.0))
        if locked_until > 0.0 and now >= locked_until:
            count, locked_until = 0, 0.0

        count += 1
        if count >= limit:
            locked_until = now + duration
        self._login_attempts[key] = (count, locked_until)
        return count

    def is_locked_out(self, key: str) -> bool:
        """Returns `True` if `key` is currently locked out due to excessive failed logins."""
        entry = self._login_attempts.get(key)
        if not entry:
            return False
        _, locked_until = entry
        if locked_until <= 0.0:
            return False
        if time.monotonic() >= locked_until:
            self._login_attempts.pop(key, None)
            return False
        return True

    def reset_login_attempts(self, key: str) -> None:
        """Clears recorded failed login attempts and any active lockout for `key`."""
        self._login_attempts.pop(key, None)

    @staticmethod
    def parse_cookies(header: str | None) -> dict[str, str]:
        """Safely parses an HTTP `Cookie` header without crashing on malformed pairs."""
        cookies: dict[str, str] = {}
        if not header:
            return cookies
        for part in header.split(";"):
            if "=" not in part:
                continue
            key, val = part.split("=", 1)
            key = key.strip()
            if key:
                cookies[key] = val.strip()
        return cookies

    @staticmethod
    def session_cookie(
        token: str,
        *,
        name: str = "djong_session",
        max_age: int = 86400,
        http_only: bool = True,
        same_site: str = "Lax",
        secure: bool = False,
        path: str = "/",
    ) -> str:
        """Formats a hardened `Set-Cookie` header string."""
        for label, val in (("name", name), ("token", token), ("path", path), ("same_site", same_site)):
            if any(ch in val for ch in ("\r", "\n", "\x00")):
                raise ValueError(f"Invalid control character in cookie {label}")
        parts = [f"{name}={token}", f"Path={path}", f"Max-Age={max_age}", f"SameSite={same_site}"]
        if http_only:
            parts.append("HttpOnly")
        if secure:
            parts.append("Secure")
        return "; ".join(parts)
