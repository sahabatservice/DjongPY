**Languages:** **English** | [Bahasa Indonesia](./id/migration-guides.md)

# Migration Guides

Moving an existing Python web service to `DjongPY` removes third-party framework churn while keeping familiar patterns. Below are side-by-side mappings from Flask, FastAPI, and Django.

## 1. Migrating from Flask

Flask relies on thread-local globals (`request`, `g`) and third-party extensions (`Flask-Login`, `Flask-SQLAlchemy`, `Flask-Limiter`). DjongPY passes an explicit `ctx` object to every handler and includes those batteries out of the box.

| Flask Concept | DjongPY Equivalent |
| --- | --- |
| `app = Flask(__name__)` | `app = create_app(name="My App")` |
| `@app.route("/users/<id>")` | `@app.get("/users/:id")` |
| `request.args.get("q")` | `ctx.query.get("q")` |
| `request.get_json()` | `ctx.body` (auto-parsed and sanitized) |
| `jsonify({"ok": True}), 201` | `ctx.json({"ok": True}, 201)` |
| `Blueprint("api", url_prefix="/api")` | `api = app.group("/api")` |
| `app.test_client()` | `create_test_client(app)` |

### Before (Flask) -> After (DjongPY)

```python
# DjongPY equivalent of a Flask JSON route
from djongpy import create_app

app = create_app(name="Flask Migration")

@app.get("/users/:id")
def get_user(ctx):
    ctx.json({"id": ctx.params["id"], "tab": ctx.query.get("tab", "profile")})
```

## 2. Migrating from FastAPI

FastAPI pairs Starlette with Pydantic for validation and OpenAPI docs. DjongPY replaces both with its zero-dependency `s.*` schema validator, built-in ASGI 3.0 interface, `/__djong/docs` Explorer, and Zero-API RPC actions.

| FastAPI Concept | DjongPY Equivalent |
| --- | --- |
| `app = FastAPI()` | `app = create_app(name="My API")` |
| `class Item(BaseModel): ...` | `ItemSchema = s.object({"name": s.string().min(1), "price": s.number().min(0)})` |
| `@app.post("/items")` with model param | `@app.action("items.create", ItemSchema)` or `@app.post("/items")` + `ItemSchema.parse(ctx.body)` |
| `HTTPException(status_code=403)` | `ctx.json({"ok": False, "error": "Forbidden"}, 403)` |
| `Depends(get_current_user)` | Middleware setting `ctx.user` or built-in `DjongAuth` cookie hydration |
| `uvicorn main:app` | `uvicorn main:app` (DjongApp implements ASGI 3.0 `__call__`) |

### Before (FastAPI) -> After (DjongPY)

```python
from djongpy import create_app, s

app = create_app(name="FastAPI Migration")

ItemSchema = s.object({
    "name": s.string().min(1).describe("Product name"),
    "price": s.number().min(0).describe("Unit price"),
})

@app.action("items.create", ItemSchema)
def create_item(data, ctx):
    return ctx.sql.table("items").insert(data)
```

## 3. Migrating from Django

Django bundles an ORM, migrations, auth, CSRF, and views behind a large dependency graph and settings module. DjongPY keeps the batteries-included philosophy in a compact standard-library core.

| Django Concept | DjongPY Equivalent |
| --- | --- |
| `urls.py` + `views.py` | `app.load_routes("./routes")` or `@app.get(...)` decorators |
| `models.py` + `makemigrations` | `app.sql.migrate([...])` + `app.sql.table("...")` |
| `django.contrib.auth` | `app.auth` (`scrypt` password hashing + HMAC-SHA256 tokens) + `create_rbac()` |
| `CsrfViewMiddleware` | `app.use(csrf_protection())` |
| `django.core.cache` | `app.cache` (`DjongCache` with TTL and LRU-style cap) |
| `django.utils.translation` | `app.i18n` (`DjongI18n` with `Accept-Language` resolution) |
| `manage.py test` | `python -m djongpy.cli test` |

### Incremental Migration Strategy

1. **Mount new endpoints first:** Start a DjongPY service behind your reverse proxy (Nginx/Caddy) for new RPC or MCP endpoints.
2. **Reuse existing SQLite or external DBs:** Connect directly with `DjongSQLite("app.db")` or register your PostgreSQL/MySQL driver via `register_db_driver()`.
3. **Verify with zero-port tests:** Port view tests to `create_test_client(app)` and run `python -m djongpy.cli test` in CI.

Next, inspect how DjongPY's internals fit together in [Architecture](./architecture.md).
