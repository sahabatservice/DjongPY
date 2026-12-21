**Bahasa:** [English](../routing-and-rpc.md) | **Bahasa Indonesia**

# Routing, Middleware & Zero-API RPC

## 1. Routing Programatik & File-Based

```python
from djongpy import create_app

app = create_app(name="Shop API")

@app.get("/products/:id")
def get_product(ctx):
    ctx.json({"id": ctx.params["id"], "currency": ctx.query.get("currency", "IDR")})
```

Kamu juga bisa memuat route otomatis dari folder via `app.load_routes("./routes")`:

| Path File | Pola URL |
| --- | --- |
| `routes/index.py` | `/` |
| `routes/users/[id].py` | `/users/:id` |
| `routes/docs/[...slug].py` | `/docs/*` |

## 2. Zero-API RPC & Validasi Schema (`s.*`)

```python
from djongpy import create_app, s

app = create_app()

@app.action(
    "users.register",
    s.object({
        "name": s.string().min(2).max(50),
        "email": s.string().email(),
        "role": s.enum(["member", "admin"]).default("member"),
    }),
)
def register_user(data, ctx):
    return {"registered": data}
```

## 3. Portabilitas ASGI 3.0

Setiap instance `DjongApp` langsung kompatibel dengan standar ASGI 3.0 (`app.asgi` / `__call__`), sehingga bisa dijalankan dengan `app.listen(8000)` maupun di-deploy di server ASGI seperti `uvicorn app:app`.
