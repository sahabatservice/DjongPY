**Bahasa:** [English](../ui-and-offline.md) | **Bahasa Indonesia**

# UI Reaktif & Offline

`DjongPY` merender HTML yang cepat dan aman dari XSS di server serta menyediakan micro-client reaktif zero-dependency di `/__djong/client.js` (di bawah 1 KB gzip). Anda mendapatkan reaktivitas presisi dan Zero-API RPC tanpa bundler, Node.js, atau proses build.

## 1. Server-Side Rendering Aman dari XSS

Setiap string yang berasal dari input pengguna wajib melewati `escape_html()`. Jika Anda sengaja menyisipkan markup HTML tepercaya, gunakan `raw()` secara eksplisit.

```python
from djongpy import create_app, escape_html, raw, render_page

app = create_app(name="Catatan")

@app.get("/notes")
def notes_page(ctx):
    user_input = ctx.query.get("q", "<script>alert(1)</script>")
    badge = raw('<span class="badge">Terverifikasi</span>')

    body = f"""
    <main>
      <h1>Hasil Pencarian {escape_html(badge)}</h1>
      <p>Kata kunci: {escape_html(user_input)}</p>
    </main>
    """
    ctx.page(title="Catatan", body=body, state={"query": user_input})
```

### Cara `render_page()` Melindungi State Awal

`ctx.page(...)` memanggil `render_page(title=..., body=..., state=..., head=...)`:

- Meng-escape `title` menggunakan `escape_html()`.
- Menserialisasi `state` ke `window.__DJONG_STATE__` dan mengganti `</` menjadi `<\/` agar data pengguna tidak pernah bisa keluar dari tag `<script>`.
- Menyertakan meta viewport responsif dan `/favicon.svg` bawaan.

## 2. Signal Reaktif & RPC dengan `/__djong/client.js`

DjongPY menyajikan ES module mandiri di `GET /__djong/client.js` dengan kompresi gzip otomatis (`Cache-Control: public, max-age=3600`). Modul ini mengekspor empat primitif:

| Ekspor | Signature | Deskripsi |
| --- | --- | --- |
| `signal` | `signal(initial)` | Nilai reaktif dengan getter/setter `.value` yang memicu subscriber saat berubah (`Object.is`). |
| `effect` | `effect(fn)` | Menjalankan `fn` segera dan mengulanginya setiap kali signal yang dibaca di dalamnya berubah. |
| `computed` | `computed(fn)` | Signal turunan read-only yang dijalankan oleh `effect`. |
| `call` | `await call(actionName, input = {})` | Memanggil `POST /__djong/rpc/<actionName>`, mem-parse JSON, dan mengembalikan `data.data` atau melempar error. |

### Contoh Counter Reaktif + RPC

```python
from djongpy import create_app, s

app = create_app(name="Counter Reaktif")
state = {"count": 0}

@app.action("counter.inc", s.object({"by": s.number().int().default(1)}))
def inc(data, ctx):
    state["count"] += data["by"]
    return {"count": state["count"]}

@app.get("/")
def home(ctx):
    body = """
    <main>
      <h1>Hitungan: <span id="val">0</span></h1>
      <p>Dua kali lipat: <span id="dbl">0</span></p>
      <button id="btn">+1</button>
    </main>
    <script type="module">
      import { signal, computed, effect, call } from '/__djong/client.js';

      const count = signal(window.__DJONG_STATE__.count || 0);
      const doubled = computed(() => count.value * 2);

      effect(() => {
        document.getElementById('val').textContent = String(count.value);
        document.getElementById('dbl').textContent = String(doubled.value);
      });

      document.getElementById('btn').addEventListener('click', async () => {
        const res = await call('counter.inc', { by: 1 });
        count.value = res.count;
      });
    </script>
    """
    ctx.page(title="Counter Reaktif", body=body, state={"count": state["count"]})
```

## 3. Pola Offline-First & Progressive Enhancement

Karena SSR mengirim HTML utuh pada respons pertama dan `/__djong/client.js` memakai API browser standar, ketahanan offline dapat ditambahkan tanpa paket eksternal:

- **Hidrasi dari `window.__DJONG_STATE__`:** Render data awal di server agar halaman langsung tampil pada koneksi lambat.
- **Simpan signal ke `localStorage`:** Gunakan `effect()` untuk menyinkronkan draf lokal dan kirim ulang mutasi melalui `call()` saat `navigator.onLine` kembali `true`.
- **Aset statis dengan `app.static()`:** Sajikan `manifest.json` dan service worker `sw.js` dari direktori statis Anda dengan proteksi path traversal bawaan.

```python
app.static("/static", "./public")
```

Untuk penyimpanan backend, cache, dan antrean job yang melengkapi tampilan reaktif, lanjutkan ke [Backend Batteries](./batteries-backend.md).
