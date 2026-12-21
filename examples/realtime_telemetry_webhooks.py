"""DjongPY Example: Realtime SSE, Telemetry, Webhooks, Resilience, and Studio.

Demonstrates zero-dependency production observability and realtime primitives:
- Built-in Server-Sent Events hub (`app.live` + `GET /__djong/live`)
- HMAC-SHA256 webhook signing, verification, and replay guard (`DjongWebhooks`)
- Upstream fault isolation (`CircuitBreaker` + `CircuitBreakerOpenError`)
- Prometheus metrics middleware and endpoint (`app.enable_telemetry()` + `GET /__djong/metrics`)
- Built-in runtime inspector dashboard (`GET /__djong/studio`)

Run:
    python examples/realtime_telemetry_webhooks.py
"""

from __future__ import annotations

import os
import time
from typing import Any

from djongpy import (
    CircuitBreaker,
    CircuitBreakerOpenError,
    DjongWebhooks,
    create_app,
)

WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "whsec_demo_djongpy_signing_secret")

app = create_app(name="DjongPY Realtime, Telemetry & Webhooks Example")

# 1. Enable built-in Prometheus telemetry middleware and expose GET /__djong/metrics.
app.enable_telemetry()

# 2. Initialize HMAC-SHA256 webhook signer/verifier with replay protection.
webhooks = DjongWebhooks(secret=WEBHOOK_SECRET)

# 3. Configure a CircuitBreaker to isolate failures from a flaky upstream service.
upstream_breaker = CircuitBreaker(failure_threshold=3, reset_timeout=5.0)
UPSTREAM_CALLS = 0
RECEIVED_WEBHOOKS: list[dict[str, Any]] = []

# Publish an initial SSE event so GET /__djong/live?channel=alerts has replay history immediately.
app.live.publish(
    "alerts",
    "system.ready",
    {"service": app.name, "status": "online"},
    event_id="evt_boot_1",
)


def _call_upstream_partner(should_fail: bool) -> dict[str, Any]:
    """Simulates a remote partner API call that may fail on demand."""
    global UPSTREAM_CALLS
    UPSTREAM_CALLS += 1
    if should_fail:
        raise RuntimeError("Simulated upstream partner timeout")
    return {
        "source": "live-partner",
        "call_number": UPSTREAM_CALLS,
        "timestamp": int(time.time()),
    }


@app.get("/")
def index(ctx: Any) -> None:
    """Lists available endpoints including built-in live SSE, metrics, and Studio routes."""
    ctx.json(
        {
            "ok": True,
            "service": app.name,
            "endpoints": {
                "live_sse": "GET /__djong/live?channel=alerts",
                "publish_event": "POST /api/events/publish",
                "sign_webhook": "POST /api/webhooks/sign",
                "receive_webhook": "POST /api/webhooks/receive",
                "list_webhooks": "GET /api/webhooks",
                "upstream_call": "GET /api/upstream?fail=0",
                "upstream_status": "GET /api/upstream/status",
                "metrics": "GET /__djong/metrics",
                "studio": "GET /__djong/studio",
            },
        }
    )


@app.post("/api/events/publish")
def publish_event(ctx: Any) -> None:
    """Publishes a realtime event to app.live so subscribers on /__djong/live receive it."""
    raw = ctx.body if isinstance(ctx.body, dict) else {}
    channel = str(raw.get("channel") or "alerts")
    event_name = str(raw.get("event") or "").strip()
    if not event_name:
        ctx.json({"ok": False, "error": "Field 'event' is required."}, 400)
        return

    data = raw.get("data", {})
    notified = app.live.publish(channel, event_name, data)
    ctx.json(
        {
            "ok": True,
            "channel": channel,
            "event": event_name,
            "notified_subscribers": notified,
            "stream_url": f"/__djong/live?channel={channel}",
        }
    )


@app.post("/api/webhooks/sign")
def sign_webhook(ctx: Any) -> None:
    """Signs a JSON payload with HMAC-SHA256 and returns headers for testing delivery."""
    payload = ctx.body if isinstance(ctx.body, dict) and ctx.body else {
        "event": "order.completed",
        "amount": 4200,
        "currency": "USD",
    }
    ts_param = ctx.query.get("timestamp")
    timestamp = int(ts_param) if ts_param is not None else int(time.time())
    signature = webhooks.sign(payload, timestamp=timestamp)

    ctx.json(
        {
            "ok": True,
            "headers": {
                webhooks.signature_header: signature,
                webhooks.timestamp_header: str(timestamp),
            },
            "payload": payload,
        }
    )


@app.post("/api/webhooks/receive")
def receive_webhook(ctx: Any) -> None:
    """Verifies incoming HMAC-SHA256 webhook signature and 300-second replay window."""
    signature = ctx.headers.get(webhooks.signature_header.lower(), "")
    timestamp = ctx.headers.get(webhooks.timestamp_header.lower(), "")
    payload = ctx.body if ctx.body is not None else ctx.raw_body

    valid = webhooks.verify(payload, signature, timestamp, max_age_seconds=300)
    if not valid:
        ctx.json(
            {
                "ok": False,
                "error": "Invalid webhook signature or timestamp outside replay window.",
            },
            401,
        )
        return

    record = {
        "id": f"evt_{len(RECEIVED_WEBHOOKS) + 1}",
        "received_at": int(time.time()),
        "payload": payload,
    }
    RECEIVED_WEBHOOKS.append(record)
    # Broadcast accepted webhooks to the live SSE hub as well.
    app.live.publish("webhooks", "webhook.accepted", record, event_id=record["id"])
    ctx.json({"ok": True, "accepted": record})


@app.get("/api/webhooks")
def list_webhooks(ctx: Any) -> None:
    """Lists recently verified webhook deliveries."""
    ctx.json({"ok": True, "count": len(RECEIVED_WEBHOOKS), "events": RECEIVED_WEBHOOKS})


@app.get("/api/upstream")
def call_upstream(ctx: Any) -> None:
    """Calls the simulated upstream partner through CircuitBreaker (?fail=1 triggers errors)."""
    should_fail = str(ctx.query.get("fail", "0")).lower() in ("1", "true")
    try:
        data = upstream_breaker.execute(_call_upstream_partner, should_fail)
        ctx.json(
            {
                "ok": True,
                "breaker": {
                    "state": upstream_breaker.state,
                    "failure_count": upstream_breaker.failure_count,
                    "failure_threshold": upstream_breaker.failure_threshold,
                },
                "data": data,
            }
        )
    except CircuitBreakerOpenError as exc:
        ctx.json(
            {
                "ok": False,
                "degraded": True,
                "error": str(exc),
                "breaker": {
                    "state": upstream_breaker.state,
                    "failure_count": upstream_breaker.failure_count,
                    "failure_threshold": upstream_breaker.failure_threshold,
                },
                "fallback": {"source": "cached-fallback"},
            },
            503,
        )
    except RuntimeError as exc:
        ctx.json(
            {
                "ok": False,
                "error": str(exc),
                "breaker": {
                    "state": upstream_breaker.state,
                    "failure_count": upstream_breaker.failure_count,
                    "failure_threshold": upstream_breaker.failure_threshold,
                },
            },
            502,
        )


@app.get("/api/upstream/status")
def upstream_status(ctx: Any) -> None:
    """Reports the current CircuitBreaker state without executing a call."""
    ctx.json(
        {
            "ok": True,
            "state": upstream_breaker.state,
            "failure_count": upstream_breaker.failure_count,
            "failure_threshold": upstream_breaker.failure_threshold,
            "reset_timeout": upstream_breaker.reset_timeout,
        }
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"[DjongPY] Studio dashboard: http://127.0.0.1:{port}/__djong/studio")
    print(f"[DjongPY] Prometheus metrics: http://127.0.0.1:{port}/__djong/metrics")
    print(f"[DjongPY] Live SSE stream: http://127.0.0.1:{port}/__djong/live?channel=alerts")
    app.listen(port)
