**Languages:** **English** | [Bahasa Indonesia](./id/architecture.md)

# Architecture

`DjongPY` is organized around a small, transport-agnostic core (`djongpy/core/app.py`) with zero external dependencies. Every feature—HTTP serving, ASGI 3.0, testing, RPC, MCP, and batteries—flows through the same predictable request lifecycle.

## 1. Request Lifecycle

All three transports—the built-in `ThreadingHTTPServer`, the ASGI 3.0 adapter (`app.asgi` / `app.__call__`), and the in-memory `TestClient`—convert an incoming request into a single call to `await app.handle_raw_request(...)`:

1. **Context creation:** `Context` parses `raw_path` into `path` and `query`, lowercases request headers, and records `client_ip`.
2. **Body size guard:** If `len(body) > app.max_body_bytes` (default 1 MiB), DjongPY immediately returns HTTP `413 Payload too large`.
3. **Safe JSON parsing:** When `content-type` contains `application/json`, the payload is decoded and recursively passed through `sanitize_dict()` to strip dangerous keys (`__proto__`, `prototype`, `constructor`). Invalid JSON returns HTTP `400`.
4. **Session hydration:** If `app.auth` has been initialized and a `djong_session` cookie is present, `ctx.user` is verified and populated automatically.
5. **Onion middleware pipeline:** Enabled global middlewares run in registration order around the terminal dispatcher.
6. **Terminal dispatch:**
   - Built-in endpoints: `/__djong/health`, `/__djong/client.js` (pre-compressed gzip), `/favicon.svg`, `/__djong/docs` (disabled in production), and `POST /__djong/rpc/<action>`.
   - User routes: Matched via `Router` (supporting static segments, `:param`, and `*` catch-all), running any per-route or route-group middlewares before the handler.
   - Fallback: Returns HTTP `404` if no route matched and nothing was sent.
7. **Error boundary:** Unhandled exceptions are routed to `app.on_error(handler)` or formatted as HTTP `500` JSON.

## 2. Onion Middleware Pipeline

Middlewares wrap downstream execution using an async onion model (`async def mw(ctx, next_fn)`):

```text
Request
  -> Middleware 1 (before)
    -> Middleware 2 (before)
      -> Route / RPC Terminal Handler
    <- Middleware 2 (after)
  <- Middleware 1 (after)
Response
```

- Both `async def` and plain `def` middlewares and route handlers are supported (`inspect.isawaitable`).
- Each middleware entry tracks `plugin` and `enabled`, allowing `app.disable_plugin(name)`, `app.enable_plugin(name)`, and `app.unplug(name)` to mutate the active pipeline at runtime without restarting.
- When `auto_security=True` (the default), `secure_headers()` is registered as the outermost middleware.

## 3. Lazy Batteries

DjongPY ships eight backend batteries (`db`, `sql`, `auth`, `queue`, `cache`, `i18n`, `ai`, `events`), but none of them allocate memory, open files, or initialize SQLite connections at import or startup time.

```python
app = create_app()
# app._db, app._sql, app._auth, app._queue, app._cache, app._i18n, app._ai, app._events
# are all None until accessed via app.<battery> or ctx.<battery>.
```

Each battery is exposed as a `@property` on both `DjongApp` and `Context`, so small microservices pay zero startup overhead for features they do not use.

## 4. ASGI 3.0 & Multi-Transport Portability

`DjongApp` implements the ASGI 3.0 protocol directly in `app.asgi(scope, receive, send)` and `app.__call__`:

- **`lifespan` scope:** Handles `lifespan.startup` and `lifespan.shutdown` cleanly.
- **`http` scope:** Streams request body chunks from `receive()`, delegates to `handle_raw_request()`, and emits `http.response.start` and `http.response.body`.
- **Zero-dependency development server:** `app.listen(port=8000, host="127.0.0.1", auto_port=True)` runs Python's `ThreadingHTTPServer` and automatically probes for the next free port if the requested port is busy.

## 5. Package Layout

| Module | Responsibility |
| --- | --- |
| `djongpy/core/app.py` | `DjongApp`, `Context`, `_RouteGroup`, onion pipeline, ASGI 3.0, HTTP server |
| `djongpy/core/router.py` | Path compiler (`:param`, `*`) and route matcher |
| `djongpy/core/file_router.py` | Directory scanner for `routes/` (`index.py`, `[id].py`, `[...slug].py`) |
| `djongpy/core/schema.py` | Fluent `s.*` validator, `SchemaError`, `sanitize_dict`, JSON Schema export |
| `djongpy/core/mcp.py` | JSON-RPC 2.0 MCP server (`/__djong/mcp`) and `/__djong/llms.txt` |
| `djongpy/core/testing.py` | Zero-port in-memory `TestClient` |
| `djongpy/batteries/*` | `db`, `sqlite`, `db_adapters`, `auth`, `jobs`, `cache`, `i18n`, `ai`, `security`, `static`, `extras` |
| `djongpy/plugins/defaults.py` | Default plugin wrappers and `use_defaults()` bundle |
| `djongpy/ui/ssr.py` | `escape_html`, `raw`, `render_page`, and `/__djong/client.js` |
| `djongpy/cli.py` | Scaffolding, code generators, `doctor`, `info`, `secret`, `test`, `build:docs` |
