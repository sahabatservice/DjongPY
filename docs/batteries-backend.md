**Languages:** **English** | [Bahasa Indonesia](./id/batteries-backend.md)

# Batteries-Included Backend Reference

All backend batteries in `DjongPY` are **lazy-initialized** and built strictly on Python's standard library (`0 external dependencies`).

| Battery | Access | Purpose |
| --- | --- | --- |
| `DjongDB` | `app.db` / `ctx.db` | Embedded reactive JSON document store |
| `DjongSQLite` | `app.sql` / `ctx.sql` | Native `sqlite3` with WAL mode, `migrate()`, and `table()` CRUD |
| `connect_database` | `app.connect_db(uri)` | Universal adapter (`sqlite://`, `memory://`, `json://`, custom drivers) |
| `DjongAuth` | `app.auth` / `ctx.auth` | `hashlib.scrypt` password hashing + HMAC-SHA256 tokens + cookies |
| `DjongJobs` | `app.queue` / `ctx.queue` | Priority background queue with retries, DLQ, pause/resume, cron |
| `DjongCache` | `app.cache` / `ctx.cache` | Bounded TTL cache with `get_or_set()` |
| `DjongI18n` | `app.i18n` / `ctx.i18n` | Bilingual/multi-locale translation + `Accept-Language` resolution |
| `DjongAI` | `app.ai` / `ctx.ai` | Zero-SDK OpenAI-compatible chat client over `urllib.request` |
| `DjongEvents` | `app.events` / `ctx.events` | Wildcard pub/sub event bus (`user.*`) |
| Extras | `create_rbac`, `to_csv`, `to_ndjson`, `generate_totp`, `load_env` | RBAC, formula-safe CSV, NDJSON, RFC 6238 TOTP 2FA, `.env` loader |

---

## Advanced Batteries

### 1. SSE Realtime (`LiveHub` + `/__djong/live`)

Publish real-time Server-Sent Events to subscribers without external brokers or WebSocket servers:

```python
from djongpy import LiveHub, format_sse

hub = LiveHub()
hub.publish("todos:updated", {"count": 3})
frame = format_sse("todos:updated", {"count": 3}, event_id="1")
```

Clients connect to `GET /__djong/live` to receive streamed events.

### 2. Native RFC 6455 WebSocket (`djongpy.batteries.ws`)

Zero-dependency RFC 6455 handshake and frame codec helpers for bidirectional sockets:

```python
from djongpy import compute_accept_key, encode_frame, decode_frame, build_pong_frame, build_close_frame

accept = compute_accept_key(client_key)
frame = encode_frame("hello")
decoded = decode_frame(frame)
```

### 3. Zero-SDK AI Client (`DjongAI`)

Call OpenAI-compatible chat endpoints (OpenAI, Ollama, vLLM, OpenRouter) using `urllib.request` with built-in SSRF validation:

```python
from djongpy import DjongAI

ai = DjongAI(api_key=os.environ["OPENAI_API_KEY"], model="gpt-4o-mini")
reply = ai.chat("Summarize ASGI 3.0 in one sentence.")
```

### 4. Telemetry & Prometheus (`create_telemetry`, `metrics_plugin`, `/__djong/metrics`)

Collect per-route request counts, error totals, and latencies and expose them in Prometheus text format at `GET /__djong/metrics`:

```python
from djongpy import create_telemetry, metrics_plugin

app.plugin(metrics_plugin())
```

### 5. Circuit Breaker (`CircuitBreaker`)

Prevent cascading downstream failures with a `CLOSED` / `OPEN` / `HALF_OPEN` state machine:

```python
from djongpy import CircuitBreaker, CircuitBreakerOpenError

breaker = CircuitBreaker(failure_threshold=5, reset_timeout=30.0)
result = breaker.call(lambda: call_upstream())
```

### 6. Visual Studio UI (`/__djong/studio`)

Browse registered routes, RPC actions, plugins, and health status in the built-in zero-dependency dashboard at `GET /__djong/studio`.
