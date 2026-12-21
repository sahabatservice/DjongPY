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
