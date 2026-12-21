**Languages:** **English** | [Bahasa Indonesia](./id/routing-and-rpc.md)

# Routing, Middlewares & Zero-API RPC

## 1. Programmatic & File-Based Routing

```python
from djongpy import create_app

app = create_app(name="Shop API")

@app.get("/products/:id")
def get_product(ctx):
    ctx.json({"id": ctx.params["id"], "currency": ctx.query.get("currency", "USD")})
```

You can also load Next.js-style file routes via `app.load_routes("./routes")`:

| File Path | URL Pattern |
| --- | --- |
| `routes/index.py` | `/` |
| `routes/users/[id].py` | `/users/:id` |
| `routes/docs/[...slug].py` | `/docs/*` |

## 2. Zero-API RPC & Schema Validation (`s.*`)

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

## 3. ASGI 3.0 Portability

Every `DjongApp` instance is directly ASGI 3.0 compatible (`app.asgi` / `__call__`), so you can run it with `app.listen(8000)` or deploy behind any ASGI server (`uvicorn app:app`).
