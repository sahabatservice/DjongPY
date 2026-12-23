"""XSS-safe HTML escaping, SSR page renderer, and lightweight reactive browser client."""

from __future__ import annotations

import html as _html
import json
from typing import Any


class RawHtml(str):
    """Explicit opt-in wrapper for trusted HTML content."""


def raw(markup: str) -> RawHtml:
    """Marks `markup` as trusted HTML so `escape_html()` leaves it intact."""
    return RawHtml(markup)


def escape_html(value: Any) -> str:
    """Escapes untrusted values for safe HTML interpolation unless wrapped in `raw()`."""
    if isinstance(value, RawHtml):
        return str(value)
    return _html.escape("" if value is None else str(value), quote=True)


def render_page(
    *,
    title: str = "DjongPY App",
    body: str = "",
    state: dict[str, Any] | None = None,
    head: str = "",
) -> str:
    """Renders a complete HTML5 SSR document with embedded initial state."""
    safe_state = (
        json.dumps(state or {})
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8" />\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1" />\n'
        '  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />\n'
        f"  <title>{escape_html(title)}</title>\n"
        f"  {head}\n"
        "</head>\n"
        "<body>\n"
        f"  {body}\n"
        f"  <script>window.__DJONG_STATE__ = {safe_state};</script>\n"
        "</body>\n"
        "</html>"
    )


# Zero-dependency reactive browser runtime served at /__djong/client.js
CLIENT_JS = r"""
let activeEffect = null;
export function signal(initial) {
  let value = initial;
  const subs = new Set();
  return {
    get value() { if (activeEffect) subs.add(activeEffect); return value; },
    set value(next) { if (Object.is(value, next)) return; value = next; for (const fn of [...subs]) fn(); },
  };
}
export function effect(fn) {
  const runner = () => { const prev = activeEffect; activeEffect = runner; try { fn(); } finally { activeEffect = prev; } };
  runner();
  return () => {};
}
export function computed(fn) {
  const out = signal(undefined);
  effect(() => { out.value = fn(); });
  return { get value() { return out.value; } };
}
export async function call(actionName, input = {}) {
  const res = await fetch('/__djong/rpc/' + encodeURIComponent(actionName), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  });
  const data = await res.json();
  if (!res.ok || data.ok === false) throw new Error(data.error || 'RPC failed');
  return data.data;
}
""".strip()
