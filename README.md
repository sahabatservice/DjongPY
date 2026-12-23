<p align="right"><strong>English</strong> | <a href="./README.id.md">Bahasa Indonesia</a></p>

<div align="center">

<img src="./assets/djongpy-logo.svg" alt="DjongPY Logo" width="280" />

# DjongPY

**Zero-dependency, batteries-included full-stack reactive Python framework with ASGI 3.0 portability.**

[![PyPI](https://img.shields.io/pypi/v/djongpy?style=flat-square&color=3775A9)](https://pypi.org/project/djongpy/)
[![DjongPY CI](https://github.com/sahabatservice/DjongPY/actions/workflows/ci.yml/badge.svg)](https://github.com/sahabatservice/DjongPY/actions/workflows/ci.yml)
[![DjongPY Docs](https://github.com/sahabatservice/DjongPY/actions/workflows/pages.yml/badge.svg)](https://sahabatservice.github.io/DjongPY/)
[![Dependencies: 0](https://img.shields.io/badge/Dependencies-0-16a34a)](./pyproject.toml)
[![Python >= 3.11](https://img.shields.io/badge/Python-%3E%3D3.11-3776ab)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-0284c7)](./LICENSE)

[PyPI](https://pypi.org/project/djongpy/) &middot;
[Docs](https://sahabatservice.github.io/DjongPY/) &middot;
[Playground](https://sahabatservice.github.io/DjongPY/playground.html) &middot;
[Examples](#quick-start) &middot;
[Djong Ecosystem Portal](https://sahabatservice.github.io/)

</div>

---

## Overview & Philosophy

`DjongPY` brings routing, Zero-API RPC, schema validation, native SQLite with migrations, realtime SSE and WebSocket framing, authentication, observability, and AI/MCP support into a single framework built strictly on the Python standard library (`Python >= 3.11`) with **0 external dependencies**.

Named after the Nusantara ocean-going [*Djong*](https://id.wikipedia.org/wiki/Djong_(kapal)) vessels—constructed with multi-layered wooden hulls and wooden dowels without iron nails—`DjongPY` eliminates third-party package sprawl, applies defense-in-depth security primitives out of the box, and runs on either its built-in HTTP server or any standard **ASGI 3.0** server via `app.asgi`.

---

## Quick Start

```python
from djongpy import create_app, s, secure_headers, rate_limit

app = create_app(name="DjongPY API")
app.use(secure_headers(csp=True, hsts=True))
app.use(rate_limit(window_seconds=60, max_requests=120))
app.enable_mcp()
app.enable_telemetry()

@app.get("/")
def home(ctx):
    ctx.json({"ok": True, "message": "Hello from DjongPY"})

@app.action("users.greet", s.object({"name": s.string().min(2)}))
def greet(data, ctx):
    return {"greeting": f"Hello, {data['name']}!"}

if __name__ == "__main__":
    app.listen(8000)
```

Run the built-in test suite or scaffold a new project:

```bash
python -m djongpy.cli test
python -m djongpy.cli create my-app
```

---

## Built-in Capabilities

| Domain | Capabilities | Primary APIs / Endpoints |
| --- | --- | --- |
| **Core & Routing** | Segment router (`:id`, `*`), route groups, file-based routing, Zero-API RPC, fluent schema validator, plug/unplug plugins, built-in HTTP server & ASGI 3.0 | `create_app`, `app.load_routes`, `@app.action`, `s.*`, `app.plugin`, `app.use_defaults`, `app.asgi` |
| **UI & SSR** | XSS-safe HTML escaping, `raw()` helper, SSR page renderer, lightweight reactive browser micro-client | `ctx.page`, `render_page`, `escape_html`, `raw`, `/__djong/client.js` |
| **Security** | SSRF URL guard, per-request CSP Nonce, HSTS, `scrypt` password hashing, HMAC-SHA256 tokens with `jti` revocation, brute-force login lockout, secret redaction, CSRF, rate limit, RBAC, TOTP 2FA | `is_safe_external_url`, `secure_headers`, `redact_secrets`, `DjongAuth`, `csrf_protection`, `rate_limit`, `create_rbac`, `generate_totp`, `verify_totp` |
| **Realtime** | Server-Sent Events (SSE) channel hub (`LiveHub`), RFC 6455 WebSocket handshake and frame encoder/decoder | `app.live`, `LiveHub`, `format_sse`, `/__djong/live`, `compute_accept_key`, `encode_frame`, `decode_frame` |
| **AI & MCP** | Built-in AI client (`DjongAI`), JSON-RPC 2.0 MCP server exposing validated RPC actions as tools, LLM manifest | `app.ai`, `app.enable_mcp()`, `/__djong/mcp`, `/__djong/llms.txt` |
| **Data & Backend** | Embedded JSON DB, native `sqlite3` + migrations + `table()`, universal DB adapters, TTL cache, background jobs, i18n, events, HMAC webhooks, CSV/NDJSON export, `.env` loader | `app.db`, `app.sql`, `connect_database`, `app.cache`, `app.queue`, `app.i18n`, `DjongEvents`, `DjongWebhooks`, `to_csv`, `to_ndjson`, `load_env` |
| **Telemetry & Prometheus** | HTTP request/error/latency tracking and Prometheus text exposition endpoint | `create_telemetry`, `metrics_plugin`, `app.enable_telemetry()`, `/__djong/metrics` |
| **Resilience** | `CLOSED` / `OPEN` / `HALF_OPEN` circuit breaker state machine | `CircuitBreaker`, `CircuitBreakerOpenError` |
| **Studio UI & DX** | Built-in Studio dashboard, API explorer, health probe, in-process `TestClient`, CLI scaffolding and generators | `/__djong/studio`, `/__djong/docs`, `/__djong/health`, `create_test_client`, `python -m djongpy.cli` |

---

## Installation (Windows / macOS / Linux)

Requires **Python >= 3.11** with **0 external runtime dependencies**.

### Package Manager (PyPI)

Install from [PyPI](https://pypi.org/project/djongpy/) or scaffold a new project:

```bash
pip install djongpy
```

```bash
npx create-djong my-app --lang py
```

### From Source

#### Windows (PowerShell)

```powershell
winget install Python.Python.3.12
git clone https://github.com/sahabatservice/DjongPY.git
cd DjongPY
python -m djongpy.cli doctor
python -m djongpy.cli test
```

#### macOS (Homebrew)

```bash
brew install python@3.12
git clone https://github.com/sahabatservice/DjongPY.git
cd DjongPY
python3 -m djongpy.cli doctor
python3 -m djongpy.cli test
```

#### Linux (Ubuntu / Debian)

```bash
sudo apt-get update && sudo apt-get install -y python3 git
git clone https://github.com/sahabatservice/DjongPY.git
cd DjongPY
python3 -m djongpy.cli doctor
python3 -m djongpy.cli test
```

---

## Documentation & Examples

- **Live Documentation Site:** [sahabatservice.github.io/DjongPY](https://sahabatservice.github.io/DjongPY/)
- **Interactive Playground:** [sahabatservice.github.io/DjongPY/playground.html](https://sahabatservice.github.io/DjongPY/playground.html)
- **CLI Starter Project:** Run `python -m djongpy.cli create my-app` to generate a runnable starter app.

| Guide | Description |
| --- | --- |
| [Getting Started](./docs/getting-started.md) | Requirements, project scaffolding, CLI commands, and diagnostic endpoints |
| [Routing & Zero-API RPC](./docs/routing-and-rpc.md) | Segment router, route groups, file-based routing, `@app.action`, and `s.*` |
| [Reactive UI & Offline](./docs/ui-and-offline.md) | `ctx.page()`, XSS-safe rendering, and browser micro-client |
| [Batteries Backend](./docs/batteries-backend.md) | `DjongDB`, `DjongSQLite`, `LiveHub`, `DjongAuth`, jobs, cache, i18n, and AI |
| [Security & Longevity](./docs/security-and-longevity.md) | SSRF, CSP Nonce, HSTS, token revocation, brute-force lockout, and ASGI 3.0 |
| [Plugins & Extending](./docs/plugins-and-extending.md) | Plugin lifecycle (`app.plugin`, `unplug`, `use_defaults`) |
| [API Reference](./docs/api-reference.md) | Signatures and options across core, UI, and batteries |
| [Deployment](./docs/deployment.md) | Production env vars, ASGI deployment, Docker, and probes |
| [Migration Guides](./docs/migration-guides.md) | Migrating from Flask, FastAPI, and Django |
| [Architecture](./docs/architecture.md) | Async middleware pipeline, lazy battery loading, and transport portability |

---

## Djong Ecosystem

All projects in the Djong Ecosystem share zero external dependencies and a consistent architectural model. Browse the full matrix and cross-framework benchmarks at the [Djong Ecosystem Portal](https://sahabatservice.github.io/).

| Project | Runtime / Target | External Deps | Links |
| --- | --- | --- | --- |
| **DjongJS** | Node.js >= 22 | `0` | [Docs](https://sahabatservice.github.io/DjongJS/) · [Playground](https://sahabatservice.github.io/DjongJS/playground.html) · [Source](https://github.com/sahabatservice/DjongJS) |
| **DjongPY** *(this repo)* | Python >= 3.11 (ASGI 3.0) | `0` | [Docs](https://sahabatservice.github.io/DjongPY/) · [Playground](https://sahabatservice.github.io/DjongPY/playground.html) · [Source](https://github.com/sahabatservice/DjongPY) |
| **DjongPHP** | PHP >= 8.1 (PSR-4) | `0` | [Docs](https://sahabatservice.github.io/DjongPHP/) · [Playground](https://sahabatservice.github.io/DjongPHP/playground.html) · [Source](https://github.com/sahabatservice/DjongPHP) |
| **DjongNET** | .NET 9 (Pure BCL) | `0` | [Docs](https://sahabatservice.github.io/DjongNET/) · [Playground](https://sahabatservice.github.io/DjongNET/playground.html) · [Source](https://github.com/sahabatservice/DjongNET) |
| **DjongGO** | Go >= 1.23 (`http.Handler`) | `0` | [Docs](https://sahabatservice.github.io/DjongGO/) · [Playground](https://sahabatservice.github.io/DjongGO/playground.html) · [Source](https://github.com/sahabatservice/DjongGO) |
| **DjongRS** | Rust 2021 (Pure `std`) | `0` | [Docs](https://sahabatservice.github.io/DjongRS/) · [Playground](https://sahabatservice.github.io/DjongRS/playground.html) · [Source](https://github.com/sahabatservice/DjongRS) |
| **DjongLang** | `.djong` Language (JS/Py/C11) | `0` | [Docs](https://sahabatservice.github.io/DjongLang/) · [Playground](https://sahabatservice.github.io/DjongLang/playground.html) · [Source](https://github.com/sahabatservice/DjongLang) |

---

## License

Released under the [MIT License](./LICENSE).
