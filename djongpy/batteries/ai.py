"""Zero-dependency AI client (`DjongAI`) using Python's built-in `urllib.request`."""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

from djongpy.batteries.security import is_safe_external_url


class DjongAI:
    """Calls OpenAI-compatible chat endpoints without any third-party SDK."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str = "gpt-4o-mini",
        timeout: float = 30.0,
    ) -> None:
        """Initializes the AI client with API credentials, endpoint URL, default model, and timeout."""
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = (base_url or os.environ.get("AI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model
        self.timeout = timeout

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.7,
        transport: Any = None,
        allow_private_urls: bool = False,
    ) -> dict[str, Any]:
        """Sends a chat completion request. Accepts a custom `transport` callable for testing."""
        url = f"{self.base_url}/chat/completions"
        if not allow_private_urls and not is_safe_external_url(url):
            raise ValueError(f"Blocked unsafe or private AI endpoint URL: {url}")
        payload = {"model": model or self.model, "messages": messages, "temperature": temperature}
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        if transport is not None:
            return transport(url, payload, headers)

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
