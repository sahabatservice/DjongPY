**Bahasa:** [English](./README.md) | **Bahasa Indonesia**

![DjongPY Logo](./assets/djongpy-logo.svg)

# DjongPY (v0.1.0)

**Framework Python Full-Stack Reaktif, Zero-Dependency, dan Batteries-Included**

`DjongPY` membawa filosofi kapal *Djong* Nusantara ke ekosistem Python: **0 external dependencies**, modul batteries-included yang lazy-loaded, Zero-API RPC + schema validator bawaan, SQLite + migrasi native, Auth, Queue/Cron, klien AI, server MCP, serta portabilitas standar **ASGI 3.0** — berjalan native di **Windows, macOS, dan Linux** cukup dengan **Python >= 3.11**.

---

## Mengapa DjongPY?

| Kemampuan | Stack Flask / FastAPI | Django | **DjongPY** |
| --- | --- | --- | --- |
| **External Dependencies** | Puluhan paket eksternal | Monolit berat + plugin | **0 dependencies (stdlib murni)** |
| **Zero-API RPC + Validator** | Perlu Pydantic + route manual | Perlu DRF / Ninja | **Bawaan (`@app.action` + `s.*`)** |
| **File-Based Routing** | Manual | `urls.py` manual | **Bawaan (`app.load_routes`)** |
| **SQLite + Migrasi + CRUD** | Perlu SQLAlchemy + Alembic | ORM bawaan | **Bawaan (`app.sql` + `table()`)** |
| **Auth, TOTP, CSRF, Rate Limit** | Paket tambahan | Sebagian | **Bawaan (`app.auth`, `secure_headers`, `csrf_protection`, `rate_limit`)** |
| **Queue, Cache, i18n, AI, MCP** | Celery + Redis + SDK | Paket tambahan | **Bawaan (`app.queue`, `app.cache`, `app.i18n`, `app.ai`, `app.enable_mcp()`)** |
| **Portabilitas** | ASGI / WSGI | WSGI / ASGI | **HTTP server bawaan (`auto_port`) + ASGI 3.0 (`app.asgi`)** |

---

## Mulai Cepat

```python
from djongpy import create_app, s

app = create_app(name="API Saya")
app.enable_mcp()

@app.get("/")
def home(ctx):
    ctx.json({"message": "Halo dari DjongPY"})

@app.action("users.greet", s.object({"name": s.string().min(2)}))
def greet(data, ctx):
    return {"greeting": f"Halo, {data['name']}!"}

if __name__ == "__main__":
    app.listen(8000)
```

Jalankan pengujian:

```bash
python -m djongpy.cli test
```

## Dokumentasi

- **English:** [Getting Started](./docs/getting-started.md)
- **Bahasa Indonesia:** [Memulai DjongPY](./docs/id/getting-started.md)
- **Framework Saudara (JavaScript/Node.js):** [DjongJS](https://github.com/sahabatservice/DjongJS)

## Lisensi

MIT
