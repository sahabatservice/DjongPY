"""Zero-port in-process TestClient for fast, isolated DjongPY unit tests."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any


@dataclass
class TestResponse:
    """HTTP response returned by `TestClient`."""

    status: int
    headers: dict[str, str]
    body: bytes

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    def json(self) -> Any:
        return json.loads(self.text)


class TestClient:
    """Invokes `app.handle_request()` directly in memory without opening a TCP socket."""

    def __init__(self, app: Any) -> None:
        self.app = app

    def request(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: Any = None,
        body: bytes | str | None = None,
    ) -> TestResponse:
        req_headers = {k.lower(): v for k, v in (headers or {}).items()}
        if json_body is not None:
            raw_body = json.dumps(json_body).encode("utf-8")
            req_headers.setdefault("content-type", "application/json")
        elif isinstance(body, str):
            raw_body = body.encode("utf-8")
        else:
            raw_body = body or b""

        status, resp_headers, resp_body = asyncio.run(
            self.app.handle_raw_request(method=method.upper(), raw_path=path, headers=req_headers, body=raw_body)
        )
        return TestResponse(status=status, headers=resp_headers, body=resp_body)

    def get(self, path: str, headers: dict[str, str] | None = None) -> TestResponse:
        return self.request("GET", path, headers=headers)

    def post(self, path: str, json_body: Any = None, headers: dict[str, str] | None = None, body: bytes | str | None = None) -> TestResponse:
        return self.request("POST", path, headers=headers, json_body=json_body, body=body)

    def put(self, path: str, json_body: Any = None, headers: dict[str, str] | None = None) -> TestResponse:
        return self.request("PUT", path, headers=headers, json_body=json_body)

    def patch(self, path: str, json_body: Any = None, headers: dict[str, str] | None = None) -> TestResponse:
        return self.request("PATCH", path, headers=headers, json_body=json_body)

    def delete(self, path: str, headers: dict[str, str] | None = None) -> TestResponse:
        return self.request("DELETE", path, headers=headers)

    def rpc(self, action_name: str, payload: Any = None, headers: dict[str, str] | None = None) -> TestResponse:
        return self.post(f"/__djong/rpc/{action_name}", json_body=payload if payload is not None else {}, headers=headers)


def create_test_client(app: Any) -> TestClient:
    """Creates an in-memory `TestClient` bound to `app`."""
    return TestClient(app)
