"""Server-Sent Events (SSE) realtime pub/sub hub (`LiveHub`) with zero external dependencies."""

from __future__ import annotations

import json
import secrets
import threading
from collections import deque
from typing import Any, Callable


def format_sse(
    event: str,
    data: Any,
    *,
    event_id: str | None = None,
    retry_ms: int | None = None,
) -> str:
    """Formats an event and payload as a standard Server-Sent Events (SSE) frame."""
    lines: list[str] = []
    if event_id is not None:
        safe_id = str(event_id).replace("\r", "").replace("\n", "")
        lines.append(f"id: {safe_id}")
    if retry_ms is not None:
        lines.append(f"retry: {int(retry_ms)}")

    safe_event = str(event).replace("\r", "").replace("\n", "")
    lines.append(f"event: {safe_event}")

    payload_str = data if isinstance(data, str) else json.dumps(data)
    for line in payload_str.splitlines() or [""]:
        lines.append(f"data: {line}")

    return "\n".join(lines) + "\n\n"


class LiveHub:
    """In-process channel-based SSE realtime broker supporting subscriptions and replay snapshots."""

    def __init__(self, *, max_history: int = 50) -> None:
        """Initializes the SSE hub with a per-channel history buffer limit."""
        if max_history < 0:
            raise ValueError("max_history must be >= 0")
        self._max_history = max_history
        self._lock = threading.Lock()
        self._subscribers: dict[str, dict[str, Callable[[str], Any] | None]] = {}
        self._history: dict[str, deque[str]] = {}

    @staticmethod
    def format_sse(
        event: str,
        data: Any,
        *,
        event_id: str | None = None,
        retry_ms: int | None = None,
    ) -> str:
        """Formats an SSE frame for transmission over `text/event-stream`."""
        return format_sse(event, data, event_id=event_id, retry_ms=retry_ms)

    def subscribe(
        self,
        channel: str = "default",
        callback: Callable[[str], Any] | None = None,
    ) -> str:
        """Subscribes to `channel` and returns a unique subscriber ID."""
        sub_id = secrets.token_hex(8)
        with self._lock:
            self._subscribers.setdefault(channel, {})[sub_id] = callback
        return sub_id

    def unsubscribe(self, channel_or_id: str, subscriber_id: str | None = None) -> bool:
        """Removes a subscriber by `(channel, subscriber_id)` or by `subscriber_id` alone."""
        with self._lock:
            if subscriber_id is not None:
                bucket = self._subscribers.get(channel_or_id)
                if not bucket or subscriber_id not in bucket:
                    return False
                del bucket[subscriber_id]
                if not bucket:
                    del self._subscribers[channel_or_id]
                return True

            for ch in list(self._subscribers.keys()):
                bucket = self._subscribers[ch]
                if channel_or_id in bucket:
                    del bucket[channel_or_id]
                    if not bucket:
                        del self._subscribers[ch]
                    return True
            return False

    def publish(
        self,
        channel: str,
        event: str,
        data: Any = None,
        *,
        event_id: str | None = None,
    ) -> int:
        """Publishes an SSE event to `channel`, buffers it in history, and notifies subscribers."""
        frame = format_sse(event, data, event_id=event_id)
        callbacks: list[Callable[[str], Any]] = []

        with self._lock:
            if self._max_history > 0:
                buf = self._history.get(channel)
                if buf is None:
                    buf = deque(maxlen=self._max_history)
                    self._history[channel] = buf
                buf.append(frame)

            targets = list(self._subscribers.get(channel, {}).values())
            if channel != "*":
                targets.extend(self._subscribers.get("*", {}).values())
            callbacks = [cb for cb in targets if cb is not None]
            notified = len(targets)

        for cb in callbacks:
            cb(frame)

        return notified

    def history(self, channel: str = "default") -> list[str]:
        """Returns buffered SSE frames for `channel`."""
        with self._lock:
            buf = self._history.get(channel)
            return list(buf) if buf else []

    def snapshot(self, channel: str = "default") -> str:
        """Returns an SSE stream snapshot starting with a `connected` frame plus buffered events."""
        with self._lock:
            sub_count = len(self._subscribers.get(channel, {}))
            frames = list(self._history.get(channel, ()))
        header_frame = format_sse(
            "connected",
            {"channel": channel, "subscribers": sub_count},
        )
        return header_frame + "".join(frames)

    def subscriber_count(self, channel: str | None = None) -> int:
        """Returns active subscriber count for `channel`, or total across all channels."""
        with self._lock:
            if channel is not None:
                return len(self._subscribers.get(channel, {}))
            return sum(len(bucket) for bucket in self._subscribers.values())

    def channels(self) -> list[str]:
        """Returns sorted list of channels with active subscribers or buffered history."""
        with self._lock:
            names = set(self._subscribers.keys()) | set(self._history.keys())
            return sorted(names)
