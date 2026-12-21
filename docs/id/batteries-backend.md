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
