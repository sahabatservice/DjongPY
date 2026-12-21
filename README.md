**Languages:** **English** | [Bahasa Indonesia](./README.id.md)

![DjongPY Logo](./assets/djongpy-logo.svg)

# DjongPY (v0.1.0)

**Zero-Dependency, Batteries-Included Full-Stack Reactive Python Framework**

`DjongPY` brings the Nusantara *Djong* philosophy to Python: **0 external dependencies**, lazy-initialized batteries, built-in Zero-API RPC + schema validation, native SQLite + migrations, Auth, Queue/Cron, AI client, MCP server, and standard **ASGI 3.0** portability — running natively on **Windows, macOS, and Linux** with only **Python >= 3.11**.

---

## Why DjongPY?

| Capability | Flask / FastAPI Stack | Django | **DjongPY** |
| --- | --- | --- | --- |
| **External Dependencies** | Dozens (`pydantic`, `starlette`, `uvicorn`, `sqlalchemy`, ...) | Heavy monolith + plugins | **0 dependencies (stdlib only)** |
| **Zero-API RPC + Validator** | Needs Pydantic + manual routes | Needs DRF / Ninja | **Built-in (`@app.action` + `s.*`)** |
| **File-Based Routing** | Manual | Manual `urls.py` | **Built-in (`app.load_routes`)** |
| **SQLite + Migrations + CRUD** | Needs SQLAlchemy + Alembic | Built-in ORM | **Built-in (`app.sql` + `table()`)** |
| **Auth, TOTP, CSRF, Rate Limit** | Extra packages | Partial | **Built-in (`app.auth`, `secure_headers`, `csrf_protection`, `rate_limit`)** |
| **Queue, Cache, i18n, AI, MCP** | Celery + Redis + SDKs | Extra packages | **Built-in (`app.queue`, `app.cache`, `app.i18n`, `app.ai`, `app.enable_mcp()`)** |
| **Portability** | ASGI / WSGI | WSGI / ASGI | **Built-in HTTP server (`auto_port`) + ASGI 3.0 (`app.asgi`)** |

---

## Quick Start

```python
from djongpy import create_app, s

app = create_app(name="My API")
app.enable_mcp()

@app.get("/")
def home(ctx):
    ctx.json({"message": "Hello from DjongPY"})

@app.action("users.greet", s.object({"name": s.string().min(2)}))
def greet(data, ctx):
    return {"greeting": f"Hello, {data['name']}!"}

if __name__ == "__main__":
    app.listen(8000)
```

Run tests:

```bash
python -m djongpy.cli test
```

## Documentation

- **English:** [Getting Started](./docs/getting-started.md)
- **Bahasa Indonesia:** [Memulai DjongPY](./docs/id/getting-started.md)
- **Sister Framework (JavaScript/Node.js):** [DjongJS](https://github.com/sahabatservice/DjongJS)

## License

MIT
