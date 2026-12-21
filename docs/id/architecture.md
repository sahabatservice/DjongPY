**Bahasa:** [English](../architecture.md) | **Bahasa Indonesia**

# Arsitektur

`DjongPY` dibangun di atas inti yang ringkas dan agnostik-transport (`djongpy/core/app.py`) tanpa dependensi eksternal. Semua fitur—server HTTP bawaan, ASGI 3.0, pengujian, RPC, MCP, dan battery—mengalir melalui siklus hidup request yang sama dan mudah diprediksi.

## 1. Siklus Hidup Request

Ketiga transport—`ThreadingHTTPServer` bawaan, adapter ASGI 3.0 (`app.asgi` / `app.__call__`), dan `TestClient` in-memory—menerjemahkan setiap request masuk ke satu pintu: `await app.handle_raw_request(...)`:

1. **Pembuatan `Context`:** Mem-parse `raw_path` menjadi `path` dan `query`, mengubah header menjadi huruf kecil, dan mencatat `client_ip`.
2. **Batas ukuran body:** Jika `len(body) > app.max_body_bytes` (default 1 MiB), DjongPY langsung mengembalikan HTTP `413 Payload too large`.
3. **Parsing JSON aman:** Jika `content-type` berisi `application/json`, payload di-decode lalu disaring rekursif oleh `sanitize_dict()` untuk membuang kunci berbahaya (`__proto__`, `prototype`, `constructor`). JSON tidak valid mengembalikan HTTP `400`.
4. **Hidrasi sesi:** Jika `app.auth` sudah diinisialisasi dan cookie `djong_session` ditemukan, `ctx.user` otomatis diverifikasi dan diisi.
5. **Pipeline middleware onion:** Semua middleware global yang aktif dijalankan berurutan mengelilingi dispatcher terminal.
6. **Dispatch terminal:**
   - Endpoint bawaan: `/__djong/health`, `/__djong/client.js` (sudah dikompresi gzip), `/favicon.svg`, `/__djong/docs` (nonaktif di produksi), dan `POST /__djong/rpc/<action>`.
   - Route aplikasi: Dicocokkan oleh `Router` (mendukung segmen statis, `:param`, dan wildcard `*`), termasuk middleware per-route atau route group.
   - Fallback: Mengembalikan HTTP `404` jika tidak ada route yang cocok dan respons belum dikirim.
7. **Batas error:** Exception yang tidak tertangani diteruskan ke `app.on_error(handler)` atau dikembalikan sebagai JSON HTTP `500`.

## 2. Pipeline Middleware Onion

Middleware membungkus eksekusi hilir dengan model onion asinkron (`async def mw(ctx, next_fn)`):

```text
Request
  -> Middleware 1 (sebelum)
    -> Middleware 2 (sebelum)
      -> Handler Route / RPC Terminal
    <- Middleware 2 (sesudah)
  <- Middleware 1 (sesudah)
Response
```

- Baik fungsi `async def` maupun `def` biasa didukung penuh (`inspect.isawaitable`).
- Setiap entri middleware menyimpan metadata `plugin` dan `enabled`, sehingga `app.disable_plugin(name)`, `app.enable_plugin(name)`, dan `app.unplug(name)` dapat mengubah pipeline secara langsung saat runtime.
- Saat `auto_security=True` (default), `secure_headers()` dipasang sebagai middleware terluar.

## 3. Lazy Batteries

DjongPY menyertakan delapan battery backend (`db`, `sql`, `auth`, `queue`, `cache`, `i18n`, `ai`, `events`), tetapi tidak satu pun yang mengalokasikan memori, membuka file, atau membuat koneksi SQLite saat import atau startup.

```python
app = create_app()
# app._db, app._sql, app._auth, app._queue, app._cache, app._i18n, app._ai, app._events
# semuanya bernilai None hingga pertama kali diakses melalui app.<battery> atau ctx.<battery>.
```

Setiap battery diekspos sebagai `@property` di `DjongApp` maupun `Context`, sehingga layanan kecil tidak menanggung beban startup untuk fitur yang tidak digunakan.

## 4. ASGI 3.0 & Portabilitas Multi-Transport

`DjongApp` mengimplementasikan protokol ASGI 3.0 secara langsung di `app.asgi(scope, receive, send)` dan `app.__call__`:

- **Scope `lifespan`:** Menangani event `lifespan.startup` dan `lifespan.shutdown` dengan bersih.
- **Scope `http`:** Mengumpulkan potongan body dari `receive()`, memanggil `handle_raw_request()`, lalu mengirim `http.response.start` dan `http.response.body`.
- **Server development bawaan:** `app.listen(port=8000, host="127.0.0.1", auto_port=True)` memakai `ThreadingHTTPServer` dan otomatis berpindah ke port kosong berikutnya jika port sedang terpakai.

## 5. Struktur Paket

| Modul | Tanggung Jawab |
| --- | --- |
| `djongpy/core/app.py` | `DjongApp`, `Context`, `_RouteGroup`, pipeline onion, ASGI 3.0, server HTTP |
| `djongpy/core/router.py` | Kompilator path (`:param`, `*`) dan pencocokan route |
| `djongpy/core/file_router.py` | Pemindai direktori `routes/` (`index.py`, `[id].py`, `[...slug].py`) |
| `djongpy/core/schema.py` | Validator `s.*`, `SchemaError`, `sanitize_dict`, ekspor JSON Schema |
| `djongpy/core/mcp.py` | Server MCP JSON-RPC 2.0 (`/__djong/mcp`) dan `/__djong/llms.txt` |
| `djongpy/core/testing.py` | `TestClient` in-memory tanpa membuka port |
| `djongpy/batteries/*` | `db`, `sqlite`, `db_adapters`, `auth`, `jobs`, `cache`, `i18n`, `ai`, `security`, `static`, `extras` |
| `djongpy/plugins/defaults.py` | Pembungkus plugin bawaan dan bundel `use_defaults()` |
| `djongpy/ui/ssr.py` | `escape_html`, `raw`, `render_page`, dan `/__djong/client.js` |
| `djongpy/cli.py` | Scaffolding, generator kode, `doctor`, `info`, `secret`, `test`, `build:docs` |
