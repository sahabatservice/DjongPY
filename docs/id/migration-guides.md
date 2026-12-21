**Bahasa:** [English](../migration-guides.md) | **Bahasa Indonesia**

# Panduan Migrasi

Memindahkan layanan web Python yang sudah ada ke `DjongPY` menghilangkan beban ketergantungan framework eksternal sambil mempertahankan pola yang familier. Berikut pemetaan langsung dari Flask, FastAPI, dan Django.

## 1. Migrasi dari Flask

Flask bergantung pada variabel global thread-local (`request`, `g`) serta ekstensi pihak ketiga (`Flask-Login`, `Flask-SQLAlchemy`, `Flask-Limiter`). DjongPY mengirim objek `ctx` secara eksplisit ke setiap handler dan menyertakan battery tersebut secara bawaan.

| Konsep Flask | Padanan DjongPY |
| --- | --- |
| `app = Flask(__name__)` | `app = create_app(name="My App")` |
| `@app.route("/users/<id>")` | `@app.get("/users/:id")` |
| `request.args.get("q")` | `ctx.query.get("q")` |
| `request.get_json()` | `ctx.body` (otomatis di-parse dan disanitasi) |
| `jsonify({"ok": True}), 201` | `ctx.json({"ok": True}, 201)` |
| `Blueprint("api", url_prefix="/api")` | `api = app.group("/api")` |
| `app.test_client()` | `create_test_client(app)` |

### Contoh Padanan di DjongPY

```python
from djongpy import create_app

app = create_app(name="Migrasi Flask")

@app.get("/users/:id")
def get_user(ctx):
    ctx.json({"id": ctx.params["id"], "tab": ctx.query.get("tab", "profile")})
```

## 2. Migrasi dari FastAPI

FastAPI menggabungkan Starlette dan Pydantic untuk validasi serta dokumentasi OpenAPI. DjongPY mengganti keduanya dengan validator skema `s.*` zero-dependency, antarmuka ASGI 3.0 bawaan, API Explorer `/__djong/docs`, dan Zero-API RPC.

| Konsep FastAPI | Padanan DjongPY |
| --- | --- |
| `app = FastAPI()` | `app = create_app(name="My API")` |
| `class Item(BaseModel): ...` | `ItemSchema = s.object({"name": s.string().min(1), "price": s.number().min(0)})` |
| `@app.post("/items")` dengan model | `@app.action("items.create", ItemSchema)` atau `@app.post("/items")` + `ItemSchema.parse(ctx.body)` |
| `HTTPException(status_code=403)` | `ctx.json({"ok": False, "error": "Forbidden"}, 403)` |
| `Depends(get_current_user)` | Middleware yang mengisi `ctx.user` atau hidrasi cookie `DjongAuth` bawaan |
| `uvicorn main:app` | `uvicorn main:app` (`DjongApp` mendukung ASGI 3.0 `__call__`) |

### Contoh Padanan di DjongPY

```python
from djongpy import create_app, s

app = create_app(name="Migrasi FastAPI")

ItemSchema = s.object({
    "name": s.string().min(1).describe("Nama produk"),
    "price": s.number().min(0).describe("Harga satuan"),
})

@app.action("items.create", ItemSchema)
def create_item(data, ctx):
    return ctx.sql.table("items").insert(data)
```

## 3. Migrasi dari Django

Django membundel ORM, migrasi, auth, CSRF, dan view di balik grafik dependensi dan file konfigurasi yang besar. DjongPY mempertahankan filosofi batteries-included dalam inti standard-library yang ringkas.

| Konsep Django | Padanan DjongPY |
| --- | --- |
| `urls.py` + `views.py` | `app.load_routes("./routes")` atau decorator `@app.get(...)` |
| `models.py` + `makemigrations` | `app.sql.migrate([...])` + `app.sql.table("...")` |
| `django.contrib.auth` | `app.auth` (`scrypt` + token HMAC-SHA256) + `create_rbac()` |
| `CsrfViewMiddleware` | `app.use(csrf_protection())` |
| `django.core.cache` | `app.cache` (`DjongCache` dengan TTL dan batas entri) |
| `django.utils.translation` | `app.i18n` (`DjongI18n` dengan resolusi `Accept-Language`) |
| `manage.py test` | `python -m djongpy.cli test` |

### Strategi Migrasi Bertahap

1. **Pasang endpoint baru terlebih dahulu:** Jalankan layanan DjongPY di belakang reverse proxy (Nginx/Caddy) untuk endpoint RPC atau MCP baru.
2. **Gunakan kembali database yang ada:** Hubungkan langsung ke SQLite dengan `DjongSQLite("app.db")` atau daftarkan driver PostgreSQL/MySQL lewat `register_db_driver()`.
3. **Verifikasi dengan test tanpa port:** Pindahkan unit test ke `create_test_client(app)` dan jalankan `python -m djongpy.cli test` di CI.

Selanjutnya, pelajari cara kerja internal DjongPY di [Arsitektur](./architecture.md).
