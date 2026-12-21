**Languages:** **English** | [Bahasa Indonesia](./id/ui-and-offline.md)

# Reactive UI & Offline

`DjongPY` renders fast, XSS-safe HTML on the server and ships a zero-dependency reactive browser micro-client at `/__djong/client.js` (under 1 KB gzipped). You get fine-grained reactivity and Zero-API RPC without a bundler, Node.js toolchain, or build step.

## 1. XSS-Safe Server-Side Rendering

All untrusted strings interpolated into HTML must pass through `escape_html()`. When you intentionally embed trusted markup, opt in explicitly with `raw()`.

```python
from djongpy import create_app, escape_html, raw, render_page

app = create_app(name="Notes")

@app.get("/notes")
def notes_page(ctx):
    user_input = ctx.query.get("q", "<script>alert(1)</script>")
    badge = raw('<span class="badge">Verified</span>')

    body = f"""
    <main>
      <h1>Search Results {escape_html(badge)}</h1>
      <p>Query: {escape_html(user_input)}</p>
    </main>
    """
    ctx.page(title="Notes", body=body, state={"query": user_input})
```

### How `render_page()` Protects Initial State

`ctx.page(...)` delegates to `render_page(title=..., body=..., state=..., head=...)`:

- Escapes `title` via `escape_html()`.
- Serializes `state` into `window.__DJONG_STATE__` and escapes `</` sequences to `<\/` so user data can never break out of the `<script>` tag.
- Includes a responsive viewport `<meta>` tag and the built-in `/favicon.svg`.

## 2. Reactive Signals & RPC with `/__djong/client.js`

DjongPY serves a self-contained ES module at `GET /__djong/client.js` with automatic gzip compression (`Cache-Control: public, max-age=3600`). It exports four primitives:

| Export | Signature | Description |
| --- | --- | --- |
| `signal` | `signal(initial)` | Reactive cell with `.value` getter/setter that notifies subscribers on change (`Object.is` check). |
| `effect` | `effect(fn)` | Runs `fn` immediately and re-runs whenever any signal read inside `fn` changes. |
| `computed` | `computed(fn)` | Read-only derived signal backed by an `effect`. |
| `call` | `await call(actionName, input = {})` | Calls `POST /__djong/rpc/<actionName>`, parses JSON, and returns `data.data` or throws on error. |

### Interactive Counter + RPC Example

```python
from djongpy import create_app, s

app = create_app(name="Reactive Counter")
state = {"count": 0}

@app.action("counter.inc", s.object({"by": s.number().int().default(1)}))
def inc(data, ctx):
    state["count"] += data["by"]
    return {"count": state["count"]}

@app.get("/")
def home(ctx):
    body = """
    <main>
      <h1>Count: <span id="val">0</span></h1>
      <p>Doubled: <span id="dbl">0</span></p>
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
    ctx.page(title="Reactive Counter", body=body, state={"count": state["count"]})
```

## 3. Offline-First & Progressive Enhancement Patterns

Because SSR delivers complete HTML on the first response and `/__djong/client.js` uses standard browser APIs, adding offline resilience requires zero external packages:

- **Hydrate from `window.__DJONG_STATE__`:** Render initial data on the server so pages load immediately even on flaky connections.
- **Persist signals to `localStorage`:** Wrap an `effect()` to mirror drafts or UI preferences locally and replay mutations via `call()` once `navigator.onLine` returns `true`.
- **Static assets with `app.static()`:** Serve a `manifest.json` and `sw.js` service worker directly from your static directory with built-in path-traversal protection.

```python
app.static("/static", "./public")
```

For backend storage, caching, and background jobs that pair with reactive views, continue to [Batteries Backend](./batteries-backend.md).
