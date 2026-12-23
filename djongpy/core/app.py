"""DjongPY core application runtime (`DjongApp`), onion middleware pipeline, ASGI 3.0, and built-in HTTP server."""

from __future__ import annotations

import asyncio
import gzip
import inspect
import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

from djongpy.batteries.ai import DjongAI
from djongpy.batteries.auth import DjongAuth
from djongpy.batteries.cache import DjongCache
from djongpy.batteries.db import DjongDB
from djongpy.batteries.db_adapters import connect_database
from djongpy.batteries.extras import DjongEvents
from djongpy.batteries.i18n import DjongI18n
from djongpy.batteries.jobs import DjongJobs
from djongpy.batteries.live import LiveHub
from djongpy.batteries.security import secure_headers
from djongpy.batteries.sqlite import DjongSQLite
from djongpy.batteries.static import serve_static
from djongpy.batteries.telemetry import metrics_plugin
from djongpy.core.file_router import load_file_routes
from djongpy.core.mcp import mount_mcp
from djongpy.core.router import Router
from djongpy.core.schema import BaseSchema, SchemaError, sanitize_dict
from djongpy.plugins.defaults import apply_default_plugins
from djongpy.ui.ssr import CLIENT_JS, escape_html, render_page

_DEFAULT_FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<rect width="64" height="64" rx="14" fill="#0F172A"/>'
    '<path d="M33 12 L52 38 L33 38 Z" fill="#38BDF8"/>'
    '<path d="M29 19 L29 38 L16 38 Z" fill="#7DD3FC"/>'
    '<path d="M12 42 L52 42 L46 52 L18 52 Z" fill="#E2E8F0"/>'
    '<path d="M10 56 Q22 52 34 56 T54 56" fill="none" stroke="#38BDF8" stroke-width="3" stroke-linecap="round"/>'
    "</svg>"
)


class Context:
    """Per-request context passed to routes, middlewares, and RPC actions."""

    def __init__(
        self,
        app: "DjongApp",
        *,
        method: str,
        raw_path: str,
        headers: dict[str, str],
        raw_body: bytes,
        client_ip: str = "127.0.0.1",
    ) -> None:
        """Initializes request metadata, parsed query parameters, headers, and response state."""
        self.app = app
        self.method = method.upper()
        self.raw_path = raw_path
        parsed = urlsplit(raw_path)
        self.path = parsed.path or "/"
        self.query = {k: v[0] if len(v) == 1 else v for k, v in parse_qs(parsed.query).items()}
        self.headers = {k.lower(): v for k, v in headers.items()}
        self.raw_body = raw_body
        self.client_ip = client_ip
        self.params: dict[str, str] = {}
        self.body: Any = None
        self.user: dict[str, Any] | None = None
        self.state: dict[str, Any] = {}

        self.status = 200
        self.res_headers: dict[str, str] = {}
        self.res_body: bytes = b""
        self._sent = False

    # Lazy battery proxies on ctx
    @property
    def db(self) -> DjongDB:
        """Returns the application's lazy-initialized `DjongDB` instance."""
        return self.app.db

    @property
    def sql(self) -> DjongSQLite:
        """Returns the application's lazy-initialized `DjongSQLite` instance."""
        return self.app.sql

    @property
    def auth(self) -> DjongAuth:
        """Returns the application's lazy-initialized `DjongAuth` instance."""
        return self.app.auth

    @property
    def queue(self) -> DjongJobs:
        """Returns the application's lazy-initialized `DjongJobs` queue."""
        return self.app.queue

    @property
    def cache(self) -> DjongCache:
        """Returns the application's lazy-initialized `DjongCache` instance."""
        return self.app.cache

    @property
    def i18n(self) -> DjongI18n:
        """Returns the application's lazy-initialized `DjongI18n` translator."""
        return self.app.i18n

    @property
    def ai(self) -> DjongAI:
        """Returns the application's lazy-initialized `DjongAI` client."""
        return self.app.ai

    @property
    def events(self) -> DjongEvents:
        """Returns the application's lazy-initialized `DjongEvents` bus."""
        return self.app.events

    @property
    def live(self) -> LiveHub:
        """Returns the application's lazy-initialized `LiveHub` SSE broker."""
        return self.app.live

    def json(self, data: Any, status: int = 200) -> None:
        """Serializes `data` as UTF-8 JSON and sets the HTTP response status."""
        self.status = status
        self.res_headers["content-type"] = "application/json; charset=utf-8"
        self.res_body = json.dumps(data).encode("utf-8")
        self._sent = True

    def text(self, content: str, status: int = 200) -> None:
        """Sets a UTF-8 plain-text HTTP response body and status."""
        self.status = status
        self.res_headers["content-type"] = "text/plain; charset=utf-8"
        self.res_body = content.encode("utf-8")
        self._sent = True

    def html(self, markup: str, status: int = 200) -> None:
        """Sets a UTF-8 HTML HTTP response body and status."""
        self.status = status
        self.res_headers["content-type"] = "text/html; charset=utf-8"
        self.res_body = markup.encode("utf-8")
        self._sent = True

    def page(self, *, title: str = "DjongPY", body: str = "", state: dict[str, Any] | None = None, status: int = 200) -> None:
        """Renders and sends a full HTML page with optional hydrated client state."""
        self.html(render_page(title=title, body=body, state=state), status=status)

    def set_cookie(self, cookie_header: str) -> None:
        """Sets the `Set-Cookie` response header after rejecting CRLF/NUL characters."""
        if any(ch in cookie_header for ch in ("\r", "\n", "\x00")):
            raise ValueError("Invalid control character in Set-Cookie header")
        self.res_headers["set-cookie"] = cookie_header


class _RouteGroup:
    """Scoped route group sharing a URL prefix and middlewares."""

    def __init__(self, app: "DjongApp", prefix: str, middlewares: list[Callable[..., Any]]) -> None:
        """Initializes a route group bound to `app`, `prefix`, and shared `middlewares`."""
        self._app = app
        self._prefix = "/" + prefix.strip("/")
        self._middlewares = list(middlewares)

    def _join(self, pattern: str) -> str:
        """Joins the group prefix with a relative route `pattern`."""
        clean = pattern.strip("/")
        return f"{self._prefix}/{clean}" if clean else self._prefix

    def route(self, method: str, pattern: str, handler: Callable[..., Any], middlewares: list[Callable[..., Any]] | None = None) -> Any:
        """Registers a route under the group prefix with combined group and route middlewares."""
        return self._app.route(method, self._join(pattern), handler, middlewares=[*self._middlewares, *(middlewares or [])])

    def get(self, pattern: str, handler: Callable[..., Any], middlewares: list[Callable[..., Any]] | None = None) -> Any:
        """Registers a GET route under the group prefix."""
        return self.route("GET", pattern, handler, middlewares)

    def post(self, pattern: str, handler: Callable[..., Any], middlewares: list[Callable[..., Any]] | None = None) -> Any:
        """Registers a POST route under the group prefix."""
        return self.route("POST", pattern, handler, middlewares)


class DjongApp:
    """Zero-dependency full-stack Python application with lazy batteries and ASGI 3.0 support."""

    def __init__(
        self,
        *,
        name: str = "DjongPY App",
        secret: str | None = None,
        max_body_bytes: int = 1_048_576,
        auto_security: bool = True,
        db_file: str | None = None,
        sqlite_path: str = ":memory:",
    ) -> None:
        """Initializes the application runtime, router, middleware pipeline, and lazy batteries."""
        self.name = name
        self._secret = secret or os.environ.get("DJONG_SECRET")
        self.max_body_bytes = max_body_bytes
        self._db_file = db_file
        self._sqlite_path = sqlite_path
        self.started_at = time.time()

        self.router = Router()
        self.actions: dict[str, dict[str, Any]] = {}
        self._middlewares: list[dict[str, Any]] = []
        self._plugins: dict[str, dict[str, Any]] = {}
        self._error_handler: Callable[[Exception, Context], Any] | None = None
        self._client_gzip = gzip.compress(CLIENT_JS.encode("utf-8"))

        # Lazy-initialized batteries (zero overhead until accessed)
        self._db: DjongDB | None = None
        self._sql: DjongSQLite | None = None
        self._auth: DjongAuth | None = None
        self._queue: DjongJobs | None = None
        self._cache: DjongCache | None = None
        self._i18n: DjongI18n | None = None
        self._ai: DjongAI | None = None
        self._events: DjongEvents | None = None
        self._live: LiveHub | None = None
        self._telemetry: dict[str, Any] | None = None
        self._telemetry_path: str = "/__djong/metrics"
        self.ext_db: Any = None

        if auto_security:
            self.use(secure_headers())

    # --- Lazy battery properties ---
    @property
    def db(self) -> DjongDB:
        """Lazily initializes and returns the embedded JSON document store (`DjongDB`)."""
        if self._db is None:
            self._db = DjongDB(self._db_file)
        return self._db

    @property
    def sql(self) -> DjongSQLite:
        """Lazily initializes and returns the SQLite database helper (`DjongSQLite`)."""
        if self._sql is None:
            self._sql = DjongSQLite(self._sqlite_path)
        return self._sql

    @property
    def auth(self) -> DjongAuth:
        """Lazily initializes and returns the authentication helper (`DjongAuth`)."""
        if self._auth is None:
            self._auth = DjongAuth(self._secret)
        return self._auth

    @property
    def queue(self) -> DjongJobs:
        """Lazily initializes and returns the background job queue (`DjongJobs`)."""
        if self._queue is None:
            self._queue = DjongJobs()
        return self._queue

    @property
    def cache(self) -> DjongCache:
        """Lazily initializes and returns the in-memory TTL cache (`DjongCache`)."""
        if self._cache is None:
            self._cache = DjongCache()
        return self._cache

    @property
    def i18n(self) -> DjongI18n:
        """Lazily initializes and returns the internationalization helper (`DjongI18n`)."""
        if self._i18n is None:
            self._i18n = DjongI18n()
        return self._i18n

    @property
    def ai(self) -> DjongAI:
        """Lazily initializes and returns the AI chat client (`DjongAI`)."""
        if self._ai is None:
            self._ai = DjongAI()
        return self._ai

    @property
    def events(self) -> DjongEvents:
        """Lazily initializes and returns the wildcard event bus (`DjongEvents`)."""
        if self._events is None:
            self._events = DjongEvents()
        return self._events

    @property
    def live(self) -> LiveHub:
        """Lazily initializes and returns the SSE realtime pub/sub hub (`LiveHub`)."""
        if self._live is None:
            self._live = LiveHub()
        return self._live

    def connect_db(self, uri: str, options: dict[str, Any] | None = None) -> Any:
        """Connects to any built-in or custom database driver via URI."""
        self.ext_db = connect_database(uri, options)
        return self.ext_db

    # --- Middleware & Plugins ---
    def use(self, middleware: Callable[..., Any], *, plugin_name: str | None = None) -> "DjongApp":
        """Appends a middleware callable to the request pipeline, optionally tagged with `plugin_name`."""
        self._middlewares.append({"fn": middleware, "plugin": plugin_name, "enabled": True})
        return self

    def static(self, url_prefix: str, directory: str | Path) -> "DjongApp":
        """Mounts static file serving middleware for `directory` under `url_prefix`."""
        return self.use(serve_static(url_prefix, directory))

    def plugin(self, plugin_def: dict[str, Any]) -> "DjongApp":
        """Installs a plugin definition dict, replacing any previously installed plugin of the same name."""
        name = plugin_def["name"]
        if name in self._plugins:
            self.unplug(name)
        teardown = plugin_def["setup"](self)
        self._plugins[name] = {
            "name": name,
            "version": plugin_def.get("version", "0.1.0"),
            "enabled": True,
            "teardown": teardown if callable(teardown) else plugin_def.get("teardown"),
        }
        return self

    def disable_plugin(self, name: str) -> bool:
        """Disables an installed plugin and its middlewares without removing it."""
        if name not in self._plugins:
            return False
        self._plugins[name]["enabled"] = False
        for mw in self._middlewares:
            if mw["plugin"] == name:
                mw["enabled"] = False
        return True

    def enable_plugin(self, name: str) -> bool:
        """Re-enables a previously disabled plugin and its middlewares."""
        if name not in self._plugins:
            return False
        self._plugins[name]["enabled"] = True
        for mw in self._middlewares:
            if mw["plugin"] == name:
                mw["enabled"] = True
        return True

    def unplug(self, name: str) -> bool:
        """Uninstalls a plugin, removes its middlewares, and runs its teardown hook if present."""
        entry = self._plugins.pop(name, None)
        if not entry:
            return False
        self._middlewares = [mw for mw in self._middlewares if mw["plugin"] != name]
        if callable(entry.get("teardown")):
            entry["teardown"](self)
        return True

    def list_plugins(self) -> list[dict[str, Any]]:
        """Returns metadata dictionaries for all currently installed plugins."""
        return [{"name": p["name"], "version": p["version"], "enabled": p["enabled"]} for p in self._plugins.values()]

    def use_defaults(self, options: dict[str, Any] | None = None) -> "DjongApp":
        """Installs the default plugin bundle according to `options`."""
        return apply_default_plugins(self, options)

    def enable_mcp(self) -> "DjongApp":
        """Mounts the stateless MCP JSON-RPC endpoint and `/__djong/llms.txt` manifest."""
        mount_mcp(self)
        return self

    def enable_telemetry(self, path: str = "/__djong/metrics") -> "DjongApp":
        """Enables Prometheus HTTP telemetry middleware and exposes `GET <path>`."""
        self.plugin(metrics_plugin(path))
        return self

    def on_error(self, handler: Callable[[Exception, Context], Any]) -> "DjongApp":
        """Registers a custom error handler invoked for unhandled request exceptions."""
        self._error_handler = handler
        return self

    # --- Routing & RPC ---
    def route(self, method: str, pattern: str, handler: Callable[..., Any], middlewares: list[Callable[..., Any]] | None = None) -> "DjongApp":
        """Registers a route for `method` and `pattern` with optional per-route middlewares."""
        self.router.add(method, pattern, handler, middlewares=middlewares)
        return self

    def get(self, pattern: str, handler: Callable[..., Any] | None = None, middlewares: list[Callable[..., Any]] | None = None) -> Any:
        """Registers a GET route directly or returns a decorator when `handler` is omitted."""
        if handler is None:
            return lambda fn: (self.route("GET", pattern, fn, middlewares), fn)[1]
        return self.route("GET", pattern, handler, middlewares)

    def post(self, pattern: str, handler: Callable[..., Any] | None = None, middlewares: list[Callable[..., Any]] | None = None) -> Any:
        """Registers a POST route directly or returns a decorator when `handler` is omitted."""
        if handler is None:
            return lambda fn: (self.route("POST", pattern, fn, middlewares), fn)[1]
        return self.route("POST", pattern, handler, middlewares)

    def put(self, pattern: str, handler: Callable[..., Any] | None = None, middlewares: list[Callable[..., Any]] | None = None) -> Any:
        """Registers a PUT route directly or returns a decorator when `handler` is omitted."""
        if handler is None:
            return lambda fn: (self.route("PUT", pattern, fn, middlewares), fn)[1]
        return self.route("PUT", pattern, handler, middlewares)

    def patch(self, pattern: str, handler: Callable[..., Any] | None = None, middlewares: list[Callable[..., Any]] | None = None) -> Any:
        """Registers a PATCH route directly or returns a decorator when `handler` is omitted."""
        if handler is None:
            return lambda fn: (self.route("PATCH", pattern, fn, middlewares), fn)[1]
        return self.route("PATCH", pattern, handler, middlewares)

    def delete(self, pattern: str, handler: Callable[..., Any] | None = None, middlewares: list[Callable[..., Any]] | None = None) -> Any:
        """Registers a DELETE route directly or returns a decorator when `handler` is omitted."""
        if handler is None:
            return lambda fn: (self.route("DELETE", pattern, fn, middlewares), fn)[1]
        return self.route("DELETE", pattern, handler, middlewares)

    def group(self, prefix: str, *, middlewares: list[Callable[..., Any]] | None = None) -> _RouteGroup:
        """Creates a scoped `_RouteGroup` sharing `prefix` and `middlewares`."""
        return _RouteGroup(self, prefix, middlewares or [])

    def load_routes(self, routes_dir: str | Path) -> list[str]:
        """Discovers and registers file-based routes from `routes_dir`."""
        return load_file_routes(self, routes_dir)

    def action(self, name: str, schema: BaseSchema | None = None, handler: Callable[..., Any] | None = None) -> Any:
        """Registers a validated Zero-API RPC action at `POST /__djong/rpc/<name>`."""
        if handler is None:
            def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
                """Registers `fn` as the handler for the named RPC action."""
                self.actions[name] = {"schema": schema, "handler": fn}
                return fn
            return decorator
        self.actions[name] = {"schema": schema, "handler": handler}
        return self

    # --- Pipeline Execution ---
    async def _run_pipeline(
        self,
        ctx: Context,
        terminal: Callable[[Context], Any],
        extra_middlewares: list[Callable[..., Any]] | None = None,
    ) -> None:
        """Executes enabled global and extra middlewares around `terminal` in onion order."""
        chain = [mw["fn"] for mw in self._middlewares if mw["enabled"]] + list(extra_middlewares or [])

        async def dispatch(idx: int) -> None:
            """Advances middleware execution to index `idx` or invokes `terminal`."""
            if idx < len(chain):
                res = chain[idx](ctx, lambda: dispatch(idx + 1))
                if inspect.isawaitable(res):
                    await res
            else:
                res = terminal(ctx)
                if inspect.isawaitable(res):
                    await res

        await dispatch(0)

    def _render_docs_html(self) -> str:
        """Renders the HTML API Explorer listing registered RPC actions and HTTP routes."""
        rows = "".join(
            f"<li><code>POST /__djong/rpc/{escape_html(name)}</code></li>"
            for name in self.actions
        ) or "<li>(no RPC actions registered)</li>"
        route_rows = "".join(
            f"<li><code>{escape_html(r.method)} {escape_html(r.pattern)}</code></li>"
            for r in self.router.routes
        ) or "<li>(no routes registered)</li>"
        return render_page(
            title=f"{self.name} — API Explorer",
            body=f"<h1>{escape_html(self.name)}</h1><h2>RPC Actions</h2><ul>{rows}</ul><h2>Routes</h2><ul>{route_rows}</ul>",
        )

    def _render_studio_html(self) -> str:
        """Renders the self-contained dark Visual Studio UI dashboard for routes, RPC, plugins, and health."""
        uptime = round(time.time() - self.started_at, 2)
        plugins = self.list_plugins()
        route_rows = "".join(
            f"<tr><td><span class=\"badge method\">{escape_html(r.method)}</span></td>"
            f"<td><code>{escape_html(r.pattern)}</code></td></tr>"
            for r in self.router.routes
        ) or '<tr><td colspan="2" class="muted">No routes registered</td></tr>'

        action_rows = "".join(
            f"<tr><td><code>{escape_html(name)}</code></td>"
            f"<td><code>POST /__djong/rpc/{escape_html(name)}</code></td></tr>"
            for name in self.actions
        ) or '<tr><td colspan="2" class="muted">No RPC actions registered</td></tr>'

        plugin_rows = "".join(
            f"<tr><td><code>{escape_html(p['name'])}</code></td>"
            f"<td>{escape_html(p['version'])}</td>"
            f"<td><span class=\"badge {'ok' if p['enabled'] else 'off'}\">"
            f"{'enabled' if p['enabled'] else 'disabled'}</span></td></tr>"
            for p in plugins
        ) or '<tr><td colspan="3" class="muted">No plugins installed</td></tr>'

        metrics_link = (
            f'<a href="{escape_html(self._telemetry_path)}">Metrics</a>'
            if self._telemetry is not None
            else '<span class="muted">Metrics (disabled)</span>'
        )

        head = (
            "<style>"
            ":root{color-scheme:dark;}"
            "*{box-sizing:border-box;}"
            "body{margin:0;font-family:ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;"
            "background:#0b1120;color:#e2e8f0;line-height:1.5;}"
            ".wrap{max-width:1040px;margin:0 auto;padding:28px 20px 48px;}"
            "header{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;"
            "border-bottom:1px solid #1e293b;padding-bottom:16px;margin-bottom:24px;}"
            "h1{margin:0;font-size:1.45rem;color:#f8fafc;}"
            ".subtitle{font-size:0.85rem;color:#94a3b8;}"
            "nav{display:flex;gap:14px;font-size:0.875rem;}"
            "nav a{color:#38bdf8;text-decoration:none;}"
            "nav a:hover{text-decoration:underline;}"
            ".stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:24px;}"
            ".card{background:#111827;border:1px solid #1e293b;border-radius:10px;padding:14px 16px;}"
            ".stat-label{font-size:0.75rem;text-transform:uppercase;letter-spacing:0.06em;color:#94a3b8;}"
            ".stat-val{font-size:1.35rem;font-weight:700;color:#f8fafc;margin-top:4px;}"
            ".grid{display:grid;grid-template-columns:1fr;gap:18px;}"
            "h2{margin:0 0 12px;font-size:1rem;color:#cbd5e1;}"
            "table{width:100%;border-collapse:collapse;font-size:0.875rem;}"
            "th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #1e293b;}"
            "th{color:#94a3b8;font-weight:600;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.05em;}"
            "code{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:#7dd3fc;}"
            ".badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:0.75rem;font-weight:600;}"
            ".badge.method{background:#1e3a5f;color:#7dd3fc;}"
            ".badge.ok{background:#064e3b;color:#6ee7b7;}"
            ".badge.off{background:#3f1d2e;color:#fda4af;}"
            ".muted{color:#64748b;}"
            "</style>"
        )
        body = (
            '<div class="wrap">'
            "<header>"
            f'<div><h1>{escape_html(self.name)} Studio</h1>'
            '<div class="subtitle">DjongPY Runtime Inspector</div></div>'
            "<nav>"
            '<a href="/__djong/health">Health</a>'
            '<a href="/__djong/docs">API Docs</a>'
            '<a href="/__djong/live">Live SSE</a>'
            f"{metrics_link}"
            "</nav>"
            "</header>"
            '<section class="stats">'
            '<div class="card"><div class="stat-label">Health</div><div class="stat-val">OK</div></div>'
            f'<div class="card"><div class="stat-label">Uptime</div><div class="stat-val">{uptime}s</div></div>'
            f'<div class="card"><div class="stat-label">Routes</div><div class="stat-val">{len(self.router.routes)}</div></div>'
            f'<div class="card"><div class="stat-label">RPC Actions</div><div class="stat-val">{len(self.actions)}</div></div>'
            f'<div class="card"><div class="stat-label">Plugins</div><div class="stat-val">{len(plugins)}</div></div>'
            "</section>"
            '<div class="grid">'
            '<section class="card"><h2>Routes</h2>'
            "<table><thead><tr><th>Method</th><th>Pattern</th></tr></thead>"
            f"<tbody>{route_rows}</tbody></table></section>"
            '<section class="card"><h2>RPC Actions</h2>'
            "<table><thead><tr><th>Name</th><th>Endpoint</th></tr></thead>"
            f"<tbody>{action_rows}</tbody></table></section>"
            '<section class="card"><h2>Plugins</h2>'
            "<table><thead><tr><th>Name</th><th>Version</th><th>Status</th></tr></thead>"
            f"<tbody>{plugin_rows}</tbody></table></section>"
            "</div>"
            "</div>"
        )
        return render_page(
            title=f"{self.name} - Studio",
            body=body,
            head=head,
            state={
                "name": self.name,
                "uptime_seconds": uptime,
                "routes": len(self.router.routes),
                "actions": list(self.actions.keys()),
                "plugins": plugins,
            },
        )

    async def handle_raw_request(
        self,
        *,
        method: str,
        raw_path: str,
        headers: dict[str, str],
        body: bytes,
        client_ip: str = "127.0.0.1",
    ) -> tuple[int, dict[str, str], bytes]:
        """Core transport-agnostic request handler shared by built-in HTTP, ASGI 3.0, and TestClient."""
        ctx = Context(self, method=method, raw_path=raw_path, headers=headers, raw_body=body, client_ip=client_ip)

        if len(body) > self.max_body_bytes:
            ctx.json({"ok": False, "error": "Payload too large"}, 413)
            return ctx.status, ctx.res_headers, ctx.res_body

        # Parse JSON body safely and strip prototype-pollution keys
        if body and "application/json" in ctx.headers.get("content-type", ""):
            try:
                ctx.body = sanitize_dict(json.loads(body.decode("utf-8")))
            except Exception:
                ctx.json({"ok": False, "error": "Invalid JSON body"}, 400)
                return ctx.status, ctx.res_headers, ctx.res_body

        # Hydrate authenticated user from djong_session cookie if auth was initialized
        if self._auth is not None and "cookie" in ctx.headers:
            cookies = DjongAuth.parse_cookies(ctx.headers.get("cookie"))
            token = cookies.get("djong_session")
            if token:
                ctx.user = self._auth.verify_token(token)

        async def terminal(c: Context) -> None:
            """Dispatches built-in endpoints, RPC actions, and matched application routes."""
            # Built-in endpoints
            if c.method == "GET" and c.path == "/__djong/health":
                c.json(
                    {
                        "ok": True,
                        "name": self.name,
                        "uptime_seconds": round(time.time() - self.started_at, 2),
                        "routes": len(self.router.routes),
                        "actions": list(self.actions.keys()),
                    }
                )
                return

            if c.method == "GET" and c.path == "/__djong/client.js":
                accept_enc = c.headers.get("accept-encoding", "")
                c.res_headers["content-type"] = "application/javascript; charset=utf-8"
                c.res_headers["cache-control"] = "public, max-age=3600"
                if "gzip" in accept_enc:
                    c.res_headers["content-encoding"] = "gzip"
                    c.res_body = self._client_gzip
                else:
                    c.res_body = CLIENT_JS.encode("utf-8")
                c.status = 200
                c._sent = True
                return

            if c.method == "GET" and c.path in ("/favicon.svg", "/favicon.ico"):
                c.res_headers["content-type"] = "image/svg+xml"
                c.res_body = _DEFAULT_FAVICON_SVG.encode("utf-8")
                c.status = 200
                c._sent = True
                return

            if c.method == "GET" and c.path == "/__djong/docs":
                if os.environ.get("DJONG_ENV") == "production":
                    c.json({"ok": False, "error": "Docs disabled in production"}, 404)
                    return
                c.html(self._render_docs_html())
                return

            if c.method == "GET" and c.path == "/__djong/studio":
                if os.environ.get("DJONG_ENV") == "production":
                    c.json({"ok": False, "error": "Studio disabled in production"}, 404)
                    return
                c.html(self._render_studio_html())
                return

            if c.method == "GET" and c.path == "/__djong/live":
                raw_channel = c.query.get("channel", "default")
                channel = raw_channel[0] if isinstance(raw_channel, list) else str(raw_channel)
                c.status = 200
                c.res_headers["content-type"] = "text/event-stream; charset=utf-8"
                c.res_headers["cache-control"] = "no-cache"
                c.res_headers["connection"] = "keep-alive"
                c.res_body = self.live.snapshot(channel).encode("utf-8")
                c._sent = True
                return

            if c.method == "GET" and self._telemetry is not None and c.path == self._telemetry_path:
                c.status = 200
                c.res_headers["content-type"] = "text/plain; version=0.0.4; charset=utf-8"
                c.res_body = self._telemetry["render_prometheus"]().encode("utf-8")
                c._sent = True
                return

            if c.method == "POST" and c.path.startswith("/__djong/rpc/"):
                action_name = c.path[len("/__djong/rpc/"):]
                entry = self.actions.get(action_name)
                if not entry:
                    c.json({"ok": False, "error": f"Unknown action: {action_name}"}, 404)
                    return
                try:
                    payload = c.body if c.body is not None else {}
                    parsed = entry["schema"].parse(payload) if entry["schema"] else payload
                    result = entry["handler"](parsed, c)
                    if inspect.isawaitable(result):
                        result = await result
                    c.json({"ok": True, "data": result})
                except SchemaError as exc:
                    c.json({"ok": False, "errors": exc.errors}, 400)
                return

            matched = self.router.match(c.method, c.path)
            if not matched:
                if not c._sent:
                    c.json({"ok": False, "error": "Not found"}, 404)
                return

            route_entry, params = matched
            c.params = params
            if route_entry.middlewares:
                # Run per-route middlewares around the route handler
                async def run_route(idx: int) -> None:
                    """Executes per-route middleware at `idx` or invokes the route handler."""
                    if idx < len(route_entry.middlewares):
                        res = route_entry.middlewares[idx](c, lambda: run_route(idx + 1))
                        if inspect.isawaitable(res):
                            await res
                    else:
                        res = route_entry.handler(c)
                        if inspect.isawaitable(res):
                            await res
                await run_route(0)
            else:
                res = route_entry.handler(c)
                if inspect.isawaitable(res):
                    await res

        try:
            await self._run_pipeline(ctx, terminal)
        except Exception as exc:
            if self._error_handler:
                res = self._error_handler(exc, ctx)
                if inspect.isawaitable(res):
                    await res
            else:
                ctx.json({"ok": False, "error": "Internal server error"}, 500)

        safe_headers = {
            k: v
            for k, v in ctx.res_headers.items()
            if not any(ch in k or ch in v for ch in ("\r", "\n", "\x00"))
        }
        return ctx.status, safe_headers, ctx.res_body

    # --- ASGI 3.0 Portable Interface ---
    async def asgi(self, scope: dict[str, Any], receive: Callable[..., Any], send: Callable[..., Any]) -> None:
        """Standard ASGI 3.0 callable compatible with Uvicorn, Hypercorn, and Daphne."""
        if scope["type"] == "lifespan":
            while True:
                msg = await receive()
                if msg["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                elif msg["type"] == "lifespan.shutdown":
                    await send({"type": "lifespan.shutdown.complete"})
                    return
            return

        if scope["type"] != "http":
            return

        chunks: list[bytes] = []
        while True:
            event = await receive()
            chunks.append(event.get("body", b""))
            if not event.get("more_body", False):
                break

        qs = scope.get("query_string", b"").decode("latin1")
        raw_path = scope["path"] + (f"?{qs}" if qs else "")
        headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in scope.get("headers", [])}
        client = scope.get("client")
        status, res_headers, res_body = await self.handle_raw_request(
            method=scope["method"],
            raw_path=raw_path,
            headers=headers,
            body=b"".join(chunks),
            client_ip=client[0] if client else "127.0.0.1",
        )
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [(k.encode("latin1"), v.encode("latin1")) for k, v in res_headers.items()],
            }
        )
        await send({"type": "http.response.body", "body": res_body})

    async def __call__(self, scope: dict[str, Any], receive: Callable[..., Any], send: Callable[..., Any]) -> None:
        """Allows passing `app` directly to any ASGI server (`uvicorn app:app`)."""
        await self.asgi(scope, receive, send)

    # --- Built-in Zero-Dependency HTTP Server with Auto-Port ---
    @staticmethod
    def _is_port_free(host: str, port: int) -> bool:
        """Returns `True` if no service is currently accepting TCP connections on `(host, port)`."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.2)
            return sock.connect_ex((host if host != "0.0.0.0" else "127.0.0.1", port)) != 0

    def listen(self, port: int = 8000, host: str = "127.0.0.1", *, auto_port: bool = True) -> ThreadingHTTPServer:
        """Starts the built-in multi-threaded HTTP server, auto-switching ports if busy."""
        chosen_port = port
        if auto_port:
            while not self._is_port_free(host, chosen_port) and chosen_port < port + 100:
                chosen_port += 1

        app = self

        class _Handler(BaseHTTPRequestHandler):
            """HTTP request handler bridging `ThreadingHTTPServer` to `DjongApp.handle_raw_request`."""

            def _dispatch(self) -> None:
                """Reads the incoming HTTP request, dispatches it to `app`, and writes the response."""
                length = int(self.headers.get("Content-Length", "0") or "0")
                read_len = min(max(length, 0), app.max_body_bytes + 1)
                body = self.rfile.read(read_len) if read_len > 0 else b""
                headers = {k.lower(): v for k, v in self.headers.items()}
                status, res_headers, res_body = asyncio.run(
                    app.handle_raw_request(
                        method=self.command,
                        raw_path=self.path,
                        headers=headers,
                        body=body,
                        client_ip=self.client_address[0],
                    )
                )
                self.send_response(status)
                for k, v in res_headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(res_body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(res_body)

            def do_GET(self) -> None:
                """Handles HTTP GET requests."""
                self._dispatch()

            def do_POST(self) -> None:
                """Handles HTTP POST requests."""
                self._dispatch()

            def do_PUT(self) -> None:
                """Handles HTTP PUT requests."""
                self._dispatch()

            def do_PATCH(self) -> None:
                """Handles HTTP PATCH requests."""
                self._dispatch()

            def do_DELETE(self) -> None:
                """Handles HTTP DELETE requests."""
                self._dispatch()

            def do_OPTIONS(self) -> None:
                """Handles HTTP OPTIONS requests."""
                self._dispatch()

            def do_HEAD(self) -> None:
                """Handles HTTP HEAD requests."""
                self._dispatch()

            def log_message(self, format: str, *args: Any) -> None:
                """Suppresses default `BaseHTTPRequestHandler` stderr access logging."""
                pass

        server = ThreadingHTTPServer((host, chosen_port), _Handler)
        print(f"[DjongPY] {self.name} listening on http://{host}:{chosen_port}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return server


def create_app(**kwargs: Any) -> DjongApp:
    """Factory function to create a new `DjongApp` instance."""
    return DjongApp(**kwargs)
