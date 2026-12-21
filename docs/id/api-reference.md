**Bahasa:** [English](../api-reference.md) | **Bahasa Indonesia**

# Referensi API

Semua kelas, fungsi factory, middleware, plugin, dan utilitas publik diekspor langsung dari paket root `djongpy` (`djongpy.__all__`).

## 1. Aplikasi Inti & Konteks Request

| Ekspor | Signature | Deskripsi |
| --- | --- | --- |
| `__version__` | `str` | String versi DjongPY yang terpasang. |
| `create_app` | `create_app(**kwargs) -> DjongApp` | Factory untuk membuat instance `DjongApp`. |
| `DjongApp` | `DjongApp(*, name='DjongPY App', secret=None, max_body_bytes=1048576, auto_security=True, db_file=None, sqlite_path=':memory:')` | Runtime aplikasi inti dengan router, pipeline middleware onion, lazy batteries, ASGI 3.0, dan server HTTP. |
| `Context` | `Context(app, *, method, raw_path, headers, raw_body, client_ip='127.0.0.1')` | Konteks per-request yang dikirim ke route, middleware, dan RPC action. |

### Method & Properti `DjongApp`

| Anggota | Signature | Deskripsi |
| --- | --- | --- |
| `get`, `post`, `put`, `patch`, `delete` | `app.get(pattern, handler=None, middlewares=None)` | Mendaftarkan route secara langsung atau sebagai decorator. |
| `route` | `app.route(method, pattern, handler, middlewares=None)` | Mendaftarkan route untuk metode HTTP apa pun. |
| `group` | `app.group(prefix, *, middlewares=None)` | Membuat grup route dengan prefix URL dan middleware bersama. |
| `load_routes` | `app.load_routes(routes_dir) -> list[str]` | Memuat file-based route otomatis (`index.py`, `[id].py`, `[...slug].py`). |
| `action` | `app.action(name, schema=None, handler=None)` | Mendaftarkan Zero-API RPC action tervalidasi di `POST /__djong/rpc/<name>`. |
| `use` | `app.use(middleware, *, plugin_name=None)` | Menambahkan middleware async atau sync ke pipeline onion. |
| `static` | `app.static(url_prefix, directory)` | Menyajikan direktori statis dengan proteksi path traversal. |
| `plugin` | `app.plugin(plugin_def)` | Memasang plugin `{name, version, setup, teardown?}`. |
| `enable_plugin` / `disable_plugin` | `app.enable_plugin(name) -> bool` | Mengaktifkan atau menonaktifkan plugin beserta middleware-nya saat runtime. |
| `unplug` | `app.unplug(name) -> bool` | Mencopot plugin, menghapus middleware-nya, dan menjalankan `teardown`. |
| `list_plugins` | `app.list_plugins() -> list[dict]` | Mengembalikan daftar plugin terpasang beserta status aktifnya. |
| `use_defaults` | `app.use_defaults(options=None)` | Memasang paket plugin default: security, rate-limit, CORS, dan logger. |
| `enable_mcp` | `app.enable_mcp()` | Mengekspos RPC action di `POST /__djong/mcp` dan `GET /__djong/llms.txt`. |
| `on_error` | `app.on_error(handler)` | Mengatur handler error global `(exc, ctx)`. |
| `connect_db` | `app.connect_db(uri, options=None)` | Menghubungkan driver database bawaan atau kustom berdasarkan URI. |
| `handle_raw_request` | `await app.handle_raw_request(*, method, raw_path, headers, body, client_ip='127.0.0.1')` | Entrypoint request agnostik-transport yang mengembalikan `(status, headers, body)`. |
| `asgi` / `__call__` | `await app(scope, receive, send)` | Antarmuka standar ASGI 3.0 untuk Uvicorn, Hypercorn, dan Daphne. |
| `listen` | `app.listen(port=8000, host='127.0.0.1', *, auto_port=True)` | Menjalankan server HTTP multi-thread bawaan dengan auto-port. |
| Properti lazy battery | `app.db`, `app.sql`, `app.auth`, `app.queue`, `app.cache`, `app.i18n`, `app.ai`, `app.events` | Diinisialisasi hanya saat pertama kali diakses. |

### Helper & Properti `Context`

- Atribut request: `ctx.method`, `ctx.path`, `ctx.raw_path`, `ctx.params`, `ctx.query`, `ctx.headers`, `ctx.body`, `ctx.raw_body`, `ctx.user`, `ctx.state`, `ctx.client_ip`.
- Helper respons: `ctx.json(data, status=200)`, `ctx.text(content, status=200)`, `ctx.html(markup, status=200)`, `ctx.page(title='DjongPY', body='', state=None, status=200)`, `ctx.set_cookie(cookie_header)`.
- Proxy battery: `ctx.db`, `ctx.sql`, `ctx.auth`, `ctx.queue`, `ctx.cache`, `ctx.i18n`, `ctx.ai`, `ctx.events`.

## 2. Validasi Skema & Testing

| Ekspor | Signature | Deskripsi |
| --- | --- | --- |
| `s` | `s.string()`, `s.number()`, `s.boolean()`, `s.enum(values)`, `s.array(item)`, `s.object(shape)`, `s.any()` | Namespace validator skema dengan `.min()`, `.max()`, `.nonempty()`, `.email()`, `.pattern()`, `.int()`, `.optional()`, `.default()`, `.describe()`, `.parse()`, dan `.to_json_schema()`. |
| `SchemaError` | `SchemaError(errors: list[dict[str, str]])` | Exception saat validasi gagal dengan daftar `.errors` terstruktur. |
| `TestClient` | `TestClient(app)` | Klien pengujian in-memory tanpa port (`.get()`, `.post()`, `.put()`, `.patch()`, `.delete()`, `.rpc()`, `.request()`). |
| `create_test_client` | `create_test_client(app) -> TestClient` | Factory yang mengembalikan `TestClient` terikat ke `app`. |

## 3. Data & Backend Batteries

| Ekspor | Signature | Method Utama |
| --- | --- | --- |
| `DjongDB` | `DjongDB(file_path=None)` | `.insert()`, `.get()`, `.all()`, `.find()`, `.update()`, `.delete()`, `.subscribe()` |
| `DjongSQLite` | `DjongSQLite(path=':memory:')` | `.migrate()`, `.query()`, `.get()`, `.execute()`, `.table(name)`, `.close()` |
| `connect_database` | `connect_database(uri, options=None)` | Membuka `sqlite://`, `memory://`, `json://`, atau skema URI driver kustom. |
| `register_db_driver` | `register_db_driver(scheme, factory)` | Mendaftarkan adapter database kustom untuk `connect_database()`. |
| `DjongAuth` | `DjongAuth(secret=None)` | `.hash_password()`, `.verify_password()`, `.sign_token()`, `.verify_token()`, `.session_cookie()`, `.parse_cookies()` |
| `DjongJobs` | `DjongJobs()` | `.register()`, `.enqueue()`, `.pause()`, `.resume()`, `.cron()`, `.process_all()`, `.run_sync()`, `.dlq`, `.completed` |
| `DjongCache` | `DjongCache(default_ttl=60.0, max_entries=5000)` | `.set()`, `.get()`, `.get_or_set()`, `.delete()`, `.purge_expired()`, `.clear()` |
| `DjongI18n` | `DjongI18n(default_locale='en', messages=None)` | `.add()`, `.resolve_locale()`, `.t()` |
| `DjongAI` | `DjongAI(*, api_key=None, base_url=None, model='gpt-4o-mini', timeout=30.0)` | `.chat(messages, *, model=None, temperature=0.7, transport=None)` |
| `DjongEvents` | `DjongEvents()` | `.on(pattern, callback)`, `.emit(event, payload=None)` |

## 4. Keamanan, Middleware, Plugin, SSR & Utilitas

| Ekspor | Signature | Deskripsi |
| --- | --- | --- |
| `secure_headers` | `secure_headers(extra=None)` | Menambahkan header keamanan HTTP (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, dll.). |
| `csrf_protection` | `csrf_protection(allowed_origins=None)` | Memblokir request mutasi lintas-origin (`POST`/`PUT`/`PATCH`/`DELETE`). |
| `rate_limit` | `rate_limit(*, window_seconds=60, max_requests=100, trust_proxy=False, max_entries=10000)` | Pembatas laju per-IP berbasis jendela waktu (HTTP 429 saat melampaui batas). |
| `cors` | `cors(*, origin='*', methods='...', headers='...')` | Mengatur header CORS dan menangani request preflight `OPTIONS`. |
| `logger` | `logger(sink=None)` | Mencatat metode, path, status, dan durasi dalam milidetik untuk setiap request. |
| `serve_static` | `serve_static(url_prefix, directory)` | Menyajikan file statis aman di bawah `url_prefix` dan menolak `..` dengan HTTP 403. |
| `security_plugin` | `security_plugin(extra_headers=None)` | Pembungkus plugin untuk `secure_headers()`. |
| `rate_limit_plugin` | `rate_limit_plugin(window_seconds=60, max_requests=100)` | Pembungkus plugin untuk `rate_limit()`. |
| `cors_plugin` | `cors_plugin(origin='*')` | Pembungkus plugin untuk `cors()`. |
| `logger_plugin` | `logger_plugin()` | Pembungkus plugin untuk `logger()`. |
| `create_rbac` | `create_rbac(roles: dict[str, list[str]])` | Mengembalikan `{"can": ..., "require": ...}` untuk pemeriksaan peran/izin wildcard. |
| `generate_totp` / `verify_totp` | `generate_totp(secret_b32, *, timestamp=None, step=30, digits=6)` | Pembuatan dan verifikasi kode TOTP RFC 6238. |
| `to_csv` / `to_ndjson` | `to_csv(rows)` / `to_ndjson(rows)` | Ekspor daftar dict ke CSV aman dari formula injection atau NDJSON. |
| `load_env` | `load_env(path='.env') -> dict[str, str]` | Memuat variabel `.env` ke `os.environ` tanpa menimpa variabel yang sudah ada. |
| `escape_html` / `raw` / `render_page` | `escape_html(value)`, `raw(markup)`, `render_page(*, title=..., body=..., state=..., head=...)` | Escaping HTML aman XSS, opt-in markup tepercaya, dan kerangka SSR HTML5. |
