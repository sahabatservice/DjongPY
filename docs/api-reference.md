**Languages:** **English** | [Bahasa Indonesia](./id/api-reference.md)

# API Reference

Every public class, factory, middleware, plugin, and helper is exported directly from the top-level `djongpy` package (`djongpy.__all__`).

## 1. Core Application & Request Context

| Export | Signature | Description |
| --- | --- | --- |
| `__version__` | `str` | Installed DjongPY version string. |
| `create_app` | `create_app(**kwargs) -> DjongApp` | Factory that constructs a `DjongApp` instance. |
| `DjongApp` | `DjongApp(*, name='DjongPY App', secret=None, max_body_bytes=1048576, auto_security=True, db_file=None, sqlite_path=':memory:')` | Core application runtime with router, onion middleware, lazy batteries, ASGI 3.0, and HTTP server. |
| `Context` | `Context(app, *, method, raw_path, headers, raw_body, client_ip='127.0.0.1')` | Per-request context passed to routes, middlewares, and RPC actions. |

### `DjongApp` Methods & Properties

| Member | Signature | Description |
| --- | --- | --- |
| `get`, `post`, `put`, `patch`, `delete` | `app.get(pattern, handler=None, middlewares=None)` | Registers a route directly or as a decorator. |
| `route` | `app.route(method, pattern, handler, middlewares=None)` | Registers a route for any HTTP verb. |
| `group` | `app.group(prefix, *, middlewares=None)` | Returns a scoped route group sharing a prefix and middlewares. |
| `load_routes` | `app.load_routes(routes_dir) -> list[str]` | Auto-discovers file-based routes (`index.py`, `[id].py`, `[...slug].py`). |
| `action` | `app.action(name, schema=None, handler=None)` | Registers a validated Zero-API RPC action at `POST /__djong/rpc/<name>`. |
| `use` | `app.use(middleware, *, plugin_name=None)` | Appends an async or sync middleware to the onion pipeline. |
| `static` | `app.static(url_prefix, directory)` | Mounts a path-traversal-safe static file directory. |
| `plugin` | `app.plugin(plugin_def)` | Installs a plugin `{name, version, setup, teardown?}`. |
| `enable_plugin` / `disable_plugin` | `app.enable_plugin(name) -> bool` | Toggles a registered plugin and its middlewares at runtime. |
| `unplug` | `app.unplug(name) -> bool` | Removes a plugin, detaches its middlewares, and runs `teardown`. |
| `list_plugins` | `app.list_plugins() -> list[dict]` | Lists installed plugins with name, version, and enabled state. |
| `use_defaults` | `app.use_defaults(options=None)` | Applies the default security, rate-limit, CORS, and logger plugins. |
| `enable_mcp` | `app.enable_mcp()` | Exposes RPC actions at `POST /__djong/mcp` and `GET /__djong/llms.txt`. |
| `on_error` | `app.on_error(handler)` | Sets a global error handler `(exc, ctx)`. |
| `connect_db` | `app.connect_db(uri, options=None)` | Connects to a built-in or custom database driver by URI. |
| `handle_raw_request` | `await app.handle_raw_request(*, method, raw_path, headers, body, client_ip='127.0.0.1')` | Transport-agnostic request entrypoint returning `(status, headers, body)`. |
| `asgi` / `__call__` | `await app(scope, receive, send)` | Standard ASGI 3.0 interface for Uvicorn, Hypercorn, and Daphne. |
| `listen` | `app.listen(port=8000, host='127.0.0.1', *, auto_port=True)` | Starts the built-in multi-threaded HTTP server with auto-port fallback. |
| Lazy battery properties | `app.db`, `app.sql`, `app.auth`, `app.queue`, `app.cache`, `app.i18n`, `app.ai`, `app.events` | Instantiated on first access with zero startup cost. |

### `Context` Helpers & Properties

- Request attributes: `ctx.method`, `ctx.path`, `ctx.raw_path`, `ctx.params`, `ctx.query`, `ctx.headers`, `ctx.body`, `ctx.raw_body`, `ctx.user`, `ctx.state`, `ctx.client_ip`.
- Response helpers: `ctx.json(data, status=200)`, `ctx.text(content, status=200)`, `ctx.html(markup, status=200)`, `ctx.page(title='DjongPY', body='', state=None, status=200)`, `ctx.set_cookie(cookie_header)`.
- Battery proxies: `ctx.db`, `ctx.sql`, `ctx.auth`, `ctx.queue`, `ctx.cache`, `ctx.i18n`, `ctx.ai`, `ctx.events`.

## 2. Schema Validation & Testing

| Export | Signature | Description |
| --- | --- | --- |
| `s` | `s.string()`, `s.number()`, `s.boolean()`, `s.enum(values)`, `s.array(item)`, `s.object(shape)`, `s.any()` | Fluent schema validator namespace with `.min()`, `.max()`, `.nonempty()`, `.email()`, `.pattern()`, `.int()`, `.optional()`, `.default()`, `.describe()`, `.parse()`, and `.to_json_schema()`. |
| `SchemaError` | `SchemaError(errors: list[dict[str, str]])` | Exception raised on validation failure with structured `.errors`. |
| `TestClient` | `TestClient(app)` | In-memory HTTP/RPC test client (`.get()`, `.post()`, `.put()`, `.patch()`, `.delete()`, `.rpc()`, `.request()`). |
| `create_test_client` | `create_test_client(app) -> TestClient` | Factory returning a `TestClient` bound to `app`. |

## 3. Data & Backend Batteries

| Export | Signature | Key Methods |
| --- | --- | --- |
| `DjongDB` | `DjongDB(file_path=None)` | `.insert()`, `.get()`, `.all()`, `.find()`, `.update()`, `.delete()`, `.subscribe()` |
| `DjongSQLite` | `DjongSQLite(path=':memory:')` | `.migrate()`, `.query()`, `.get()`, `.execute()`, `.table(name)`, `.close()` |
| `connect_database` | `connect_database(uri, options=None)` | Opens `sqlite://`, `memory://`, `json://`, or any registered custom URI scheme. |
| `register_db_driver` | `register_db_driver(scheme, factory)` | Registers a custom database adapter factory for `connect_database()`. |
| `DjongAuth` | `DjongAuth(secret=None)` | `.hash_password()`, `.verify_password()`, `.sign_token()`, `.verify_token()`, `.session_cookie()`, `.parse_cookies()` |
| `DjongJobs` | `DjongJobs()` | `.register()`, `.enqueue()`, `.pause()`, `.resume()`, `.cron()`, `.process_all()`, `.run_sync()`, `.dlq`, `.completed` |
| `DjongCache` | `DjongCache(default_ttl=60.0, max_entries=5000)` | `.set()`, `.get()`, `.get_or_set()`, `.delete()`, `.purge_expired()`, `.clear()` |
| `DjongI18n` | `DjongI18n(default_locale='en', messages=None)` | `.add()`, `.resolve_locale()`, `.t()` |
| `DjongAI` | `DjongAI(*, api_key=None, base_url=None, model='gpt-4o-mini', timeout=30.0)` | `.chat(messages, *, model=None, temperature=0.7, transport=None)` |
| `DjongEvents` | `DjongEvents()` | `.on(pattern, callback)`, `.emit(event, payload=None)` |

## 4. Security, Middleware, Plugins, SSR & Utilities

| Export | Signature | Description |
| --- | --- | --- |
| `secure_headers` | `secure_headers(extra=None)` | Adds defensive HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, etc.). |
| `csrf_protection` | `csrf_protection(allowed_origins=None)` | Blocks cross-origin state-changing requests (`POST`/`PUT`/`PATCH`/`DELETE`). |
| `rate_limit` | `rate_limit(*, window_seconds=60, max_requests=100, trust_proxy=False, max_entries=10000)` | Fixed-window per-IP rate limiter returning HTTP 429 on overflow. |
| `cors` | `cors(*, origin='*', methods='...', headers='...')` | Sets CORS headers and handles `OPTIONS` preflight requests. |
| `logger` | `logger(sink=None)` | Logs method, path, status, and duration in milliseconds for each request. |
| `serve_static` | `serve_static(url_prefix, directory)` | Serves files safely under `url_prefix` and rejects `..` traversal with HTTP 403. |
| `security_plugin` | `security_plugin(extra_headers=None)` | Plugin wrapper around `secure_headers()`. |
| `rate_limit_plugin` | `rate_limit_plugin(window_seconds=60, max_requests=100)` | Plugin wrapper around `rate_limit()`. |
| `cors_plugin` | `cors_plugin(origin='*')` | Plugin wrapper around `cors()`. |
| `logger_plugin` | `logger_plugin()` | Plugin wrapper around `logger()`. |
| `create_rbac` | `create_rbac(roles: dict[str, list[str]])` | Returns `{"can": ..., "require": ...}` for wildcard role/permission checks. |
| `generate_totp` / `verify_totp` | `generate_totp(secret_b32, *, timestamp=None, step=30, digits=6)` | RFC 6238 TOTP code generation and time-window verification. |
| `to_csv` / `to_ndjson` | `to_csv(rows)` / `to_ndjson(rows)` | Exports list-of-dicts to formula-injection-safe CSV or newline-delimited JSON. |
| `load_env` | `load_env(path='.env') -> dict[str, str]` | Loads `.env` key-value pairs into `os.environ` without overwriting existing vars. |
| `escape_html` / `raw` / `render_page` | `escape_html(value)`, `raw(markup)`, `render_page(*, title=..., body=..., state=..., head=...)` | XSS-safe HTML escaping, trusted markup opt-in, and full HTML5 SSR shell. |
