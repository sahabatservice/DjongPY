<p align="right"><a href="./README.md">English</a> | <strong>Bahasa Indonesia</strong></p>

<div align="center">

<img src="./assets/djongpy-logo.svg" alt="Logo DjongPY" width="280" />

# DjongPY

**Framework Python full-stack reaktif, zero-dependency, dan batteries-included dengan portabilitas ASGI 3.0.**

[![PyPI](https://img.shields.io/pypi/v/djongpy?style=flat-square&color=3775A9)](https://pypi.org/project/djongpy/)
[![DjongPY CI](https://github.com/sahabatservice/DjongPY/actions/workflows/ci.yml/badge.svg)](https://github.com/sahabatservice/DjongPY/actions/workflows/ci.yml)
[![Dokumentasi DjongPY](https://github.com/sahabatservice/DjongPY/actions/workflows/pages.yml/badge.svg)](https://sahabatservice.github.io/DjongPY/id/)
[![Dependencies: 0](https://img.shields.io/badge/Dependencies-0-16a34a)](./pyproject.toml)
[![Python >= 3.11](https://img.shields.io/badge/Python-%3E%3D3.11-3776ab)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-0284c7)](./LICENSE)

[PyPI](https://pypi.org/project/djongpy/) &middot;
[Docs](https://sahabatservice.github.io/DjongPY/id/) &middot;
[Playground](https://sahabatservice.github.io/DjongPY/playground.html) &middot;
[Examples](#mulai-cepat) &middot;
[Djong Ecosystem Portal](https://sahabatservice.github.io/)

</div>

---

## Ringkasan & Filosofi

`DjongPY` menyatukan HTTP routing, Zero-API RPC, validasi skema, SQLite native dengan migrasi, transport realtime SSE dan WebSocket, autentikasi, observabilitas, serta dukungan AI/MCP ke dalam satu framework yang dibangun murni di atas standard library Python (`Python >= 3.11`) dengan **0 dependency eksternal**.

Mengambil inspirasi dari kapal samudra [*Djong*](https://id.wikipedia.org/wiki/Djong_(kapal)) Nusantara—yang dibangun dengan lambung berlapis dan pasak kayu tanpa paku besi—`DjongPY` menghilangkan ketergantungan paket pihak ketiga, menerapkan keamanan berlapis secara bawaan, dan berjalan baik di server HTTP bawaan maupun server standar **ASGI 3.0** melalui `app.asgi`.

---

## Mulai Cepat

```python
from djongpy import create_app, s, secure_headers, rate_limit

app = create_app(name="DjongPY API")
app.use(secure_headers(csp=True, hsts=True))
app.use(rate_limit(window_seconds=60, max_requests=120))
app.enable_mcp()
app.enable_telemetry()

@app.get("/")
def home(ctx):
    ctx.json({"ok": True, "message": "Halo dari DjongPY"})

@app.action("users.greet", s.object({"name": s.string().min(2)}))
def greet(data, ctx):
    return {"greeting": f"Halo, {data['name']}!"}

if __name__ == "__main__":
    app.listen(8000)
```

Jalankan test suite bawaan atau buat proyek baru:

```bash
python -m djongpy.cli test
python -m djongpy.cli create my-app
```

---

## Kapabilitas Bawaan

| Domain | Kapabilitas | API / Endpoint Utama |
| --- | --- | --- |
| **Core & Routing** | Segment router (`:id`, `*`), grup route, file-based routing, Zero-API RPC, validator skema, plugin plug/unplug, HTTP server bawaan & ASGI 3.0 | `create_app`, `app.load_routes`, `@app.action`, `s.*`, `app.plugin`, `app.use_defaults`, `app.asgi` |
| **UI & SSR** | Escaping HTML anti-XSS, helper `raw()`, renderer halaman SSR, micro-client reaktif ringan untuk browser | `ctx.page`, `render_page`, `escape_html`, `raw`, `/__djong/client.js` |
| **Keamanan** | Guard SSRF URL, CSP Nonce per-request, HSTS, hashing password `scrypt`, token HMAC-SHA256 dengan pencabutan `jti`, lockout brute-force login, redaksi secret, CSRF, rate limit, RBAC, TOTP 2FA | `is_safe_external_url`, `secure_headers`, `redact_secrets`, `DjongAuth`, `csrf_protection`, `rate_limit`, `create_rbac`, `generate_totp`, `verify_totp` |
| **Realtime** | Hub Server-Sent Events (SSE) (`LiveHub`), handshake dan encoder/decoder frame WebSocket RFC 6455 | `app.live`, `LiveHub`, `format_sse`, `/__djong/live`, `compute_accept_key`, `encode_frame`, `decode_frame` |
| **AI & MCP** | Klien AI bawaan (`DjongAI`), server MCP JSON-RPC 2.0 yang mengekspos RPC action sebagai tool, manifes LLM | `app.ai`, `app.enable_mcp()`, `/__djong/mcp`, `/__djong/llms.txt` |
| **Data & Backend** | DB JSON tertanam, `sqlite3` native + migrasi + `table()`, adapter DB universal, cache TTL, job antrean, i18n, event, webhook HMAC, ekspor CSV/NDJSON, loader `.env` | `app.db`, `app.sql`, `connect_database`, `app.cache`, `app.queue`, `app.i18n`, `DjongEvents`, `DjongWebhooks`, `to_csv`, `to_ndjson`, `load_env` |
| **Telemetri & Prometheus** | Pelacakan request/error/latensi HTTP dan endpoint eksposisi teks Prometheus | `create_telemetry`, `metrics_plugin`, `app.enable_telemetry()`, `/__djong/metrics` |
| **Resiliensi** | Mesin status circuit breaker `CLOSED` / `OPEN` / `HALF_OPEN` | `CircuitBreaker`, `CircuitBreakerOpenError` |
| **Studio UI & DX** | Dashboard Studio bawaan, API explorer, probe kesehatan, `TestClient` in-process, scaffolding & generator CLI | `/__djong/studio`, `/__djong/docs`, `/__djong/health`, `create_test_client`, `python -m djongpy.cli` |

---

## Instalasi (Windows / macOS / Linux)

Membutuhkan **Python >= 3.11** dengan **0 dependency runtime eksternal**.

### Package Manager (PyPI)

Pasang langsung dari [PyPI](https://pypi.org/project/djongpy/) atau buat proyek baru dengan `create-djong`:

```bash
pip install djongpy
```

```bash
npx create-djong my-app --lang py
```

### Dari Source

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

## Dokumentasi & Contoh

- **Situs Dokumentasi:** [sahabatservice.github.io/DjongPY/id/](https://sahabatservice.github.io/DjongPY/id/)
- **Playground Interaktif:** [sahabatservice.github.io/DjongPY/playground.html](https://sahabatservice.github.io/DjongPY/playground.html)
- **Proyek Starter CLI:** Jalankan `python -m djongpy.cli create my-app` untuk membuat aplikasi starter siap jalan.

| Panduan | Deskripsi |
| --- | --- |
| [Memulai DjongPY](./docs/id/getting-started.md) | Persyaratan, scaffolding proyek, perintah CLI, dan endpoint diagnostik |
| [Routing & Zero-API RPC](./docs/id/routing-and-rpc.md) | Segment router, grup route, file-based routing, `@app.action`, dan `s.*` |
| [UI Reaktif & Offline](./docs/id/ui-and-offline.md) | `ctx.page()`, rendering anti-XSS, dan micro-client browser |
| [Backend Batteries](./docs/id/batteries-backend.md) | `DjongDB`, `DjongSQLite`, `LiveHub`, `DjongAuth`, jobs, cache, i18n, dan AI |
| [Keamanan & 20 Tahun](./docs/id/security-and-longevity.md) | SSRF, CSP Nonce, HSTS, pencabutan token, lockout brute-force, dan ASGI 3.0 |
| [Plugin & Ekstensi](./docs/id/plugins-and-extending.md) | Siklus hidup plugin (`app.plugin`, `unplug`, `use_defaults`) |
| [Referensi API](./docs/id/api-reference.md) | Signature dan opsi modul core, UI, dan batteries |
| [Deployment](./docs/id/deployment.md) | Env produksi, deployment ASGI, Docker, dan probe kesehatan |
| [Panduan Migrasi](./docs/id/migration-guides.md) | Migrasi dari Flask, FastAPI, dan Django |
| [Arsitektur](./docs/id/architecture.md) | Pipeline middleware async, lazy loading batteries, dan portabilitas transport |

---

## Ekosistem Djong

Seluruh proyek di Ekosistem Djong dibangun tanpa dependency eksternal dengan model arsitektur yang konsisten. Lihat matriks lengkap dan benchmark lintas bahasa di [Djong Ecosystem Portal](https://sahabatservice.github.io/).

| Proyek | Runtime / Target | External Deps | Tautan |
| --- | --- | --- | --- |
| **DjongJS** | Node.js >= 22 | `0` | [Docs](https://sahabatservice.github.io/DjongJS/id/) · [Playground](https://sahabatservice.github.io/DjongJS/playground.html) · [Source](https://github.com/sahabatservice/DjongJS) |
| **DjongPY** *(repo ini)* | Python >= 3.11 (ASGI 3.0) | `0` | [Docs](https://sahabatservice.github.io/DjongPY/id/) · [Playground](https://sahabatservice.github.io/DjongPY/playground.html) · [Source](https://github.com/sahabatservice/DjongPY) |
| **DjongPHP** | PHP >= 8.1 (PSR-4) | `0` | [Docs](https://sahabatservice.github.io/DjongPHP/id/) · [Playground](https://sahabatservice.github.io/DjongPHP/playground.html) · [Source](https://github.com/sahabatservice/DjongPHP) |
| **DjongNET** | .NET 9 (Pure BCL) | `0` | [Docs](https://sahabatservice.github.io/DjongNET/id/) · [Playground](https://sahabatservice.github.io/DjongNET/playground.html) · [Source](https://github.com/sahabatservice/DjongNET) |
| **DjongGO** | Go >= 1.23 (`http.Handler`) | `0` | [Docs](https://sahabatservice.github.io/DjongGO/id/) · [Playground](https://sahabatservice.github.io/DjongGO/playground.html) · [Source](https://github.com/sahabatservice/DjongGO) |
| **DjongRS** | Rust 2021 (Pure `std`) | `0` | [Docs](https://sahabatservice.github.io/DjongRS/id/) · [Playground](https://sahabatservice.github.io/DjongRS/playground.html) · [Source](https://github.com/sahabatservice/DjongRS) |
| **DjongLang** | Bahasa `.djong` (JS/Py/C11) | `0` | [Docs](https://sahabatservice.github.io/DjongLang/id/) · [Playground](https://sahabatservice.github.io/DjongLang/playground.html) · [Source](https://github.com/sahabatservice/DjongLang) |

---

## Lisensi

Dirilis di bawah [Lisensi MIT](./LICENSE).
