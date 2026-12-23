**Bahasa:** [English](../batteries-backend.md) | **Bahasa Indonesia**

# Referensi Backend Batteries-Included

Seluruh modul backend di `DjongPY` bersifat **lazy-initialized** dan dibangun murni di atas standard library Python (`0 external dependencies`).

| Baterai | Akses | Fungsi |
| --- | --- | --- |
| `DjongDB` | `app.db` / `ctx.db` | Document store JSON reaktif bawaan |
| `DjongSQLite` | `app.sql` / `ctx.sql` | `sqlite3` native dengan mode WAL, `migrate()`, dan CRUD `table()` |
| `connect_database` | `app.connect_db(uri)` | Adapter universal (`sqlite://`, `memory://`, `json://`, driver kustom) |
| `DjongAuth` | `app.auth` / `ctx.auth` | Hashing password `scrypt` + token HMAC-SHA256 + cookie |
| `DjongJobs` | `app.queue` / `ctx.queue` | Antrean job prioritas dengan retry, DLQ, pause/resume, cron |
| `DjongCache` | `app.cache` / `ctx.cache` | Cache TTL dengan `get_or_set()` |
| `DjongI18n` | `app.i18n` / `ctx.i18n` | Terjemahan multi-bahasa + deteksi `Accept-Language` |
| `DjongAI` | `app.ai` / `ctx.ai` | Klien AI OpenAI-compatible tanpa SDK eksternal |
| `DjongEvents` | `app.events` / `ctx.events` | Event bus pub/sub wildcard (`user.*`) |
| Extras | `create_rbac`, `to_csv`, `to_ndjson`, `generate_totp`, `load_env` | RBAC, ekspor CSV aman, NDJSON, TOTP 2FA, loader `.env` |

---

## Baterai Lanjutan

### 1. SSE Realtime (`LiveHub` + `/__djong/live`)

Kirim Server-Sent Events secara real-time ke pelanggan tanpa broker eksternal atau server WebSocket terpisah:

```python
from djongpy import LiveHub, format_sse

hub = LiveHub()
hub.publish("todos:updated", {"count": 3})
frame = format_sse("todos:updated", {"count": 3}, event_id="1")
```

Klien terhubung ke `GET /__djong/live` untuk menerima aliran event.

### 2. WebSocket Native RFC 6455 (`djongpy.batteries.ws`)

Helper handshake dan codec frame RFC 6455 tanpa dependensi eksternal untuk komunikasi dua arah:

```python
from djongpy import compute_accept_key, encode_frame, decode_frame, build_pong_frame, build_close_frame

accept = compute_accept_key(client_key)
frame = encode_frame("hello")
decoded = decode_frame(frame)
```

### 3. Klien AI Zero-SDK (`DjongAI`)

Panggil endpoint chat OpenAI-compatible (OpenAI, Ollama, vLLM, OpenRouter) menggunakan `urllib.request` dengan validasi SSRF bawaan:

```python
from djongpy import DjongAI

ai = DjongAI(api_key=os.environ["OPENAI_API_KEY"], model="gpt-4o-mini")
reply = ai.chat("Jelaskan ASGI 3.0 dalam satu kalimat.")
```

### 4. Telemetri & Prometheus (`create_telemetry`, `metrics_plugin`, `/__djong/metrics`)

Kumpulkan jumlah permintaan per route, total error, dan latensi lalu ekspor dalam format teks Prometheus di `GET /__djong/metrics`:

```python
from djongpy import create_telemetry, metrics_plugin

app.plugin(metrics_plugin())
```

### 5. Circuit Breaker (`CircuitBreaker`)

Cegah kegagalan berantai pada layanan hilir menggunakan state machine `CLOSED` / `OPEN` / `HALF_OPEN`:

```python
from djongpy import CircuitBreaker, CircuitBreakerOpenError

breaker = CircuitBreaker(failure_threshold=5, reset_timeout=30.0)
result = breaker.call(lambda: call_upstream())
```

### 6. Visual Studio UI (`/__djong/studio`)

Periksa daftar route, RPC actions, plugin terpasang, dan status kesehatan runtime melalui dashboard bawaan tanpa dependensi di `GET /__djong/studio`.
