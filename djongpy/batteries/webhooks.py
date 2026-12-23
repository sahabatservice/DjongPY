"""Zero-dependency HMAC-SHA256 signed webhooks (`DjongWebhooks`) with replay protection and SSRF guard."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import urllib.request
from typing import Any

from djongpy.batteries.security import is_safe_external_url


class DjongWebhooks:
    """Signs, verifies, and delivers outbound webhooks with HMAC-SHA256 and SSRF protection."""

    def __init__(
        self,
        secret: str,
        *,
        timeout: float = 15.0,
        signature_header: str = "X-Djong-Signature",
        timestamp_header: str = "X-Djong-Timestamp",
    ) -> None:
        """Initializes the webhook helper with signing secret, HTTP timeout, and header names."""
        if not secret:
            raise ValueError("Webhook secret must not be empty")
        self.secret = secret.encode("utf-8")
        self.timeout = timeout
        self.signature_header = signature_header
        self.timestamp_header = timestamp_header

    @staticmethod
    def _serialize_payload(payload: bytes | str | dict[str, Any] | list[Any]) -> bytes:
        """Deterministically serializes a webhook payload to UTF-8 bytes."""
        if isinstance(payload, bytes):
            return payload
        if isinstance(payload, str):
            return payload.encode("utf-8")
        return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")

    def sign(
        self,
        payload: bytes | str | dict[str, Any] | list[Any],
        timestamp: int | None = None,
    ) -> str:
        """Computes an HMAC-SHA256 signature (`sha256=<hex>`) over `<timestamp>.<payload>`."""
        ts = int(time.time()) if timestamp is None else int(timestamp)
        body = self._serialize_payload(payload)
        signed_content = f"{ts}.".encode("ascii") + body
        digest = hmac.new(self.secret, signed_content, hashlib.sha256).hexdigest()
        return f"sha256={digest}"

    def verify(
        self,
        payload: bytes | str | dict[str, Any] | list[Any],
        signature: str,
        timestamp: int | str,
        max_age_seconds: int = 300,
        *,
        now: int | None = None,
    ) -> bool:
        """Verifies a webhook signature in constant time and enforces a replay-protection window."""
        if not signature or max_age_seconds < 0:
            return False
        try:
            ts = int(timestamp)
        except (TypeError, ValueError):
            return False

        current = int(time.time()) if now is None else int(now)
        if abs(current - ts) > max_age_seconds:
            return False

        expected = self.sign(payload, timestamp=ts)
        return hmac.compare_digest(signature.strip(), expected)

    def send(
        self,
        url: str,
        payload: bytes | str | dict[str, Any] | list[Any],
        *,
        transport: Any = None,
        allow_private_urls: bool = False,
        timestamp: int | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """Delivers a signed webhook POST request after validating `url` against SSRF rules."""
        if not allow_private_urls and not is_safe_external_url(url):
            raise ValueError(f"Blocked unsafe or private webhook URL: {url}")

        ts = int(time.time()) if timestamp is None else int(timestamp)
        body = self._serialize_payload(payload)
        signature = self.sign(body, timestamp=ts)
        req_headers = {
            "Content-Type": "application/json",
            self.signature_header: signature,
            self.timestamp_header: str(ts),
            **(headers or {}),
        }

        if transport is not None:
            return transport(url, body, req_headers)

        req = urllib.request.Request(
            url,
            data=body,
            headers=req_headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return {
                "status": resp.status,
                "body": resp.read().decode("utf-8", errors="replace"),
            }
