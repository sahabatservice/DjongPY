"""Static bilingual GitHub Pages documentation builder for DjongPY.

Compiles `docs/*.md` (English) and `docs/id/*.md` (Indonesian) into `dist-site/`
using only the Python standard library. Output includes a sidebar with brand,
a topbar with language pills, a previous/next pager, copy buttons on code
blocks, a playground page, and `index.html` entry points for both languages.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from djongpy.ui.ssr import escape_html  # noqa: E402

OUT = ROOT / "dist-site"
SITE_BASE = "https://sahabatservice.github.io/DjongPY"
REPO_URL = "https://github.com/sahabatservice/DjongPY"

# Ordered navigation manifest shared by the English and Indonesian builds
DOCS = [
    {"slug": "getting-started", "title": "Getting Started", "title_id": "Memulai"},
    {"slug": "routing-and-rpc", "title": "Routing & RPC", "title_id": "Routing & RPC"},
    {"slug": "ui-and-offline", "title": "Reactive UI & Offline", "title_id": "UI Reaktif & Offline"},
    {"slug": "batteries-backend", "title": "Batteries Backend", "title_id": "Backend Batteries"},
    {"slug": "security-and-longevity", "title": "Security & 20-Year Longevity", "title_id": "Keamanan & 20 Tahun"},
    {"slug": "plugins-and-extending", "title": "Plugins & Extending", "title_id": "Plugin & Ekstensi"},
    {"slug": "api-reference", "title": "API Reference", "title_id": "Referensi API"},
    {"slug": "deployment", "title": "Deployment", "title_id": "Deployment"},
    {"slug": "migration-guides", "title": "Migration Guides", "title_id": "Panduan Migrasi"},
    {"slug": "architecture", "title": "Architecture", "title_id": "Arsitektur"},
]

CURRENT_FRAMEWORK = "DjongPY"
ECOSYSTEM = [
    {"name": "DjongJS", "repo": "DjongJS", "stack": "Node.js 22+ & Signals"},
    {"name": "DjongPY", "repo": "DjongPY", "stack": "Python 3.11+ & ASGI 3.0"},
    {"name": "DjongPHP", "repo": "DjongPHP", "stack": "PHP 8.1+ & 0 Composer"},
    {"name": "DjongNET", "repo": "DjongNET", "stack": ".NET 9 & 0 NuGet"},
    {"name": "DjongGO", "repo": "DjongGO", "stack": "Go & Single Binary"},
    {"name": "DjongRS", "repo": "DjongRS", "stack": "Rust & Pure std"},
]


def ecosystem_url(repo: str, is_id: bool) -> str:
    """Returns the live GitHub Pages URL for a Djong ecosystem framework."""
    return f"https://sahabatservice.github.io/{repo}/{'id/' if is_id else ''}"


def slugify_heading(text: str) -> str:
    """Builds a URL-safe anchor id from heading text."""
    cleaned = re.sub(r"[^a-z0-9\s-]", "", text.lower()).strip()
    return re.sub(r"\s+", "-", cleaned)


def normalize_href(href: str) -> str:
    """Rewrites relative `.md` links to `.html` and neutralizes dangerous protocols."""
    h = href.strip()
    if re.match(r"^(javascript|data|vbscript):", h, re.I):
        return "#"
    if re.match(r"^https?://", h, re.I) or h.startswith("#"):
        return h
    return re.sub(r"\.md(#.*)?$", r".html\1", h, flags=re.I)


def render_inline(text: str) -> str:
    """Renders code spans, links, bold, and italic on already-escaped text."""
    tokens: list[str] = []

    def stash_code(m: re.Match[str]) -> str:
        # Code spans are protected first so their content is never reformatted
        tokens.append(f"<code>{m.group(1)}</code>")
        return f"@@CODE_{len(tokens) - 1}@@"

    out = re.sub(r"`([^`]+)`", stash_code, text)

    def link(m: re.Match[str]) -> str:
        href = normalize_href(m.group(2))
        attrs = ' target="_blank" rel="noopener noreferrer"' if re.match(r"^https?://", href, re.I) else ""
        return f'<a href="{href}"{attrs}>{m.group(1)}</a>'

    out = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"(^|[\s(])\*([^*\s][^*]*)\*(?=[\s).,;:!?]|$)", r"\1<em>\2</em>", out)
    for idx, snippet in enumerate(tokens):
        out = out.replace(f"@@CODE_{idx}@@", snippet)
    return out


def table_cells(line: str) -> list[str]:
    """Splits a Markdown table row into trimmed cells."""
    return [c.strip() for c in line.strip().strip("|").split("|")]


def is_table_separator(line: str) -> bool:
    """Detects a GFM table separator row such as `| --- | :---: |`."""
    t = line.strip()
    if "|" not in t or "-" not in t:
        return False
    return all(re.match(r"^:?-{3,}:?$", c) for c in table_cells(t))


# Block-level starts that terminate a paragraph
_BLOCK_START = re.compile(r"^(#{1,4}\s+|```|[-*]\s+|\d+\.\s+|>|(-{3,}|\*{3,}|_{3,})$)")


def render_markdown(md: str) -> str:
    """Converts GitHub-flavored Markdown into XSS-safe semantic HTML."""
    lines = md.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        t = lines[i].strip()
        if not t:
            i += 1
            continue

        # Fenced code block with copy button
        fence = re.match(r"^```(\w*)$", t)
        if fence:
            lang = fence.group(1) or "text"
            buf: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append(
                '<div class="code-block"><div class="code-head">'
                f'<span>{escape_html(lang)}</span>'
                '<button type="button" class="copy-btn" onclick="copyCode(this)">Copy</button></div>'
                f"<pre><code>{escape_html(chr(10).join(buf))}</code></pre></div>"
            )
            continue

        # Headings with anchor ids
        hm = re.match(r"^(#{1,4})\s+(.+)$", t)
        if hm:
            lvl = len(hm.group(1))
            title = hm.group(2).strip()
            out.append(f'<h{lvl} id="{slugify_heading(title)}">{render_inline(escape_html(title))}</h{lvl}>')
            i += 1
            continue

        # Horizontal rule
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", t):
            out.append("<hr />")
            i += 1
            continue

        # GFM table
        if "|" in t and i + 1 < len(lines) and is_table_separator(lines[i + 1]):
            headers = table_cells(t)
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip() and "|" in lines[i]:
                rows.append(table_cells(lines[i]))
                i += 1
            thead = "<thead><tr>" + "".join(f"<th>{render_inline(escape_html(h))}</th>" for h in headers) + "</tr></thead>"
            tbody = "<tbody>" + "".join(
                "<tr>" + "".join(f"<td>{render_inline(escape_html(r[k] if k < len(r) else ''))}</td>" for k in range(len(headers))) + "</tr>"
                for r in rows
            ) + "</tbody>"
            out.append(f'<div class="table-wrap"><table>{thead}{tbody}</table></div>')
            continue

        # Blockquote
        if t.startswith(">"):
            quote: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            out.append(f"<blockquote><p>{render_inline(escape_html(' '.join(quote)))}</p></blockquote>")
            continue

        # Unordered list
        if re.match(r"^[-*]\s+", t):
            items: list[str] = []
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(f"<li>{render_inline(escape_html(re.sub(r'^[-*]\s+', '', lines[i].strip())))}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", t):
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(f"<li>{render_inline(escape_html(re.sub(r'^\d+\.\s+', '', lines[i].strip())))}</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
            continue

        # Paragraph: gather contiguous plain lines
        para: list[str] = []
        while (
            i < len(lines)
            and lines[i].strip()
            and not _BLOCK_START.match(lines[i].strip())
            and not ("|" in lines[i] and i + 1 < len(lines) and is_table_separator(lines[i + 1]))
        ):
            para.append(lines[i].strip())
            i += 1
        if not para:  # safety net: never loop forever on unexpected input
            para.append(t)
            i += 1
        out.append(f"<p>{render_inline(escape_html(' '.join(para)))}</p>")
    return "\n".join(out)


# Shared stylesheet (plain string so CSS braces need no escaping)
STYLE = """
    :root { --bg:#0b1120; --surface:#0f172a; --surface-2:#111827; --border:#1e293b; --text:#e2e8f0; --muted:#94a3b8; --heading:#f8fafc; --accent:#38bdf8; --accent-soft:rgba(56,189,248,0.12); }
    * { box-sizing: border-box; }
    body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); display:grid; grid-template-columns:276px minmax(0,1fr); min-height:100vh; line-height:1.65; }
    aside { position:sticky; top:0; height:100vh; overflow-y:auto; background:var(--surface); border-right:1px solid var(--border); padding:22px 18px; display:flex; flex-direction:column; }
    .brand { display:block; padding:4px 4px 18px; margin-bottom:14px; border-bottom:1px solid var(--border); }
    .brand img { display:block; width:220px; max-width:100%; height:auto; }
    .nav-label { font-size:11px; font-weight:700; letter-spacing:0.08em; text-transform:uppercase; color:#64748b; padding:0 10px 8px; }
    aside ul { list-style:none; padding:0; margin:0; }
    aside li { margin:2px 0; }
    aside li a { display:block; padding:8px 12px; border-radius:8px; color:var(--muted); text-decoration:none; font-size:14px; }
    aside li a:hover { background:rgba(148,163,184,0.08); color:var(--heading); }
    aside li a.active { background:var(--accent-soft); color:var(--accent); font-weight:600; }
    .sidebar-footer { margin-top:auto; padding-top:16px; border-top:1px solid var(--border); display:flex; flex-direction:column; gap:6px; }
    .sidebar-footer a { color:var(--muted); text-decoration:none; font-size:13px; padding:6px 10px; border-radius:6px; }
    .sidebar-footer a:hover { color:var(--accent); background:rgba(148,163,184,0.08); }
    main { padding:24px 48px 64px; max-width:960px; width:100%; }
    .topbar { display:flex; justify-content:space-between; align-items:center; gap:16px; flex-wrap:wrap; padding-bottom:16px; margin-bottom:28px; border-bottom:1px solid var(--border); }
    .topbar-title { font-size:13px; color:var(--muted); font-weight:600; }
    .topbar-actions { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
    .pill { display:inline-flex; align-items:center; padding:6px 12px; border-radius:999px; font-size:13px; font-weight:500; text-decoration:none; color:var(--muted); border:1px solid var(--border); background:var(--surface); }
    .pill:hover { color:var(--heading); border-color:#334155; }
    .pill.active { color:var(--accent); border-color:rgba(56,189,248,0.45); background:var(--accent-soft); }
    .pill.primary { background:#0284c7; border-color:#0284c7; color:#f8fafc; font-weight:600; }
    .pill.primary:hover { background:#0369a1; border-color:#0369a1; }
    article h1 { font-size:32px; line-height:1.25; color:var(--heading); margin:0 0 16px; letter-spacing:-0.02em; }
    article h2 { font-size:22px; line-height:1.3; color:var(--heading); margin:34px 0 12px; padding-bottom:8px; border-bottom:1px solid var(--border); }
    article h3 { font-size:17px; color:var(--heading); margin:24px 0 8px; }
    article h4 { font-size:15px; color:var(--heading); margin:18px 0 6px; }
    article p { margin:0 0 14px; color:#cbd5e1; }
    article a { color:var(--accent); text-decoration:none; }
    article a:hover { text-decoration:underline; }
    article ul, article ol { margin:0 0 16px; padding-left:22px; color:#cbd5e1; }
    article li { margin:6px 0; }
    article hr { border:none; border-top:1px solid var(--border); margin:28px 0; }
    article blockquote { margin:16px 0; padding:12px 16px; border-left:3px solid var(--accent); background:var(--surface); border-radius:0 8px 8px 0; }
    article blockquote p { margin:0; }
    code { font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; background:#1e293b; color:#7dd3fc; padding:2px 6px; border-radius:5px; font-size:13px; }
    .code-block { margin:16px 0 20px; border:1px solid var(--border); border-radius:10px; overflow:hidden; background:var(--surface-2); }
    .code-head { display:flex; justify-content:space-between; align-items:center; padding:7px 14px; background:var(--surface); border-bottom:1px solid var(--border); font-size:12px; color:var(--muted); text-transform:lowercase; }
    .copy-btn { background:transparent; border:1px solid #334155; color:var(--muted); border-radius:6px; padding:2px 8px; font-size:11px; cursor:pointer; }
    .copy-btn:hover { color:var(--heading); border-color:var(--accent); }
    pre { margin:0; padding:16px; overflow-x:auto; font-size:13.5px; line-height:1.55; }
    pre code { background:none; color:#e2e8f0; padding:0; font-size:13.5px; }
    .table-wrap { width:100%; overflow-x:auto; margin:16px 0 22px; border:1px solid var(--border); border-radius:10px; background:var(--surface); }
    table { width:100%; border-collapse:collapse; font-size:14px; text-align:left; }
    th { background:#131f33; color:var(--heading); font-weight:600; padding:11px 14px; border-bottom:1px solid var(--border); white-space:nowrap; }
    td { padding:10px 14px; border-bottom:1px solid var(--border); color:#cbd5e1; vertical-align:top; }
    tbody tr:last-child td { border-bottom:none; }
    tbody tr:hover { background:rgba(56,189,248,0.04); }
    .pager { display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-top:40px; padding-top:24px; border-top:1px solid var(--border); }
    .pager-card { display:flex; flex-direction:column; padding:14px 16px; border:1px solid var(--border); border-radius:10px; background:var(--surface); text-decoration:none; }
    .pager-card:hover { border-color:var(--accent); }
    .pager-next { text-align:right; }
    .pager-label { font-size:12px; color:var(--muted); margin-bottom:4px; }
    .pager-title { font-size:15px; font-weight:600; color:var(--accent); }
    .eco-switcher { margin-top:18px; padding-top:14px; border-top:1px solid var(--border); }
    .eco-pills { display:flex; flex-wrap:wrap; gap:6px; padding:0 6px; }
    .eco-pill { display:inline-flex; align-items:center; padding:4px 9px; border-radius:999px; font-size:12px; font-weight:500; text-decoration:none; color:var(--muted); border:1px solid var(--border); background:var(--bg); transition:border-color 0.15s, color 0.15s, background 0.15s; }
    .eco-pill:hover { color:var(--heading); border-color:#334155; }
    .eco-pill.active { color:var(--accent); border-color:rgba(56,189,248,0.45); background:var(--accent-soft); font-weight:600; }
    .eco-section { margin-top:32px; padding-top:24px; border-top:1px solid var(--border); }
    .eco-heading { margin:0 0 14px; font-size:15px; font-weight:600; color:var(--heading); }
    .eco-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(160px, 1fr)); gap:10px; }
    .eco-card { display:flex; flex-direction:column; gap:4px; padding:12px 14px; border:1px solid var(--border); border-radius:10px; background:var(--surface); text-decoration:none; transition:border-color 0.15s, background 0.15s; }
    .eco-card:hover { border-color:var(--accent); background:rgba(56,189,248,0.05); }
    .eco-card-name { font-size:14px; font-weight:600; color:var(--accent); }
    .eco-card-stack { font-size:12px; color:var(--muted); line-height:1.4; }
    .field { display:flex; flex-direction:column; gap:6px; margin:0 0 14px; }
    .field label { font-size:13px; color:var(--muted); }
    .field input, .field textarea { background:var(--surface-2); color:var(--text); border:1px solid var(--border); border-radius:8px; padding:9px 12px; font-family:ui-monospace,Consolas,monospace; font-size:13.5px; }
    .field textarea { min-height:96px; }
    .btn { background:#0284c7; color:#f8fafc; border:none; border-radius:8px; padding:9px 16px; font-weight:600; cursor:pointer; }
    .btn:hover { background:#0369a1; }
    #pg-out { min-height:60px; white-space:pre-wrap; }
    @media (max-width: 860px) {
      body { grid-template-columns:1fr; }
      aside { position:static; height:auto; border-right:none; border-bottom:1px solid var(--border); }
      main { padding:20px 18px 48px; }
      .pager { grid-template-columns:1fr; }
    }
"""

# Clipboard helper used by every code block copy button
COPY_SCRIPT = """
    function copyCode(btn) {
      var code = btn.closest('.code-block').querySelector('code').innerText;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(code).then(function () {
          btn.textContent = 'Copied';
          setTimeout(function () { btn.textContent = 'Copy'; }, 1500);
        });
      }
    }
"""


def extract_description(md: str, fallback: str) -> str:
    """Extracts a concise plain-text description from Markdown content."""
    lines = md.replace("\r\n", "\n").split("\n")
    in_fence = False
    parts: list[str] = []
    for raw in lines:
        t = raw.strip()
        if t.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not t:
            if parts:
                break
            continue
        if re.match(r"^(#{1,6}\s|>|[-*]\s|\d+\.\s|\||---|\*\*\*|___|\*\*Languages:|\*\*Bahasa:)", t):
            if parts:
                break
            continue
        parts.append(t)
    plain = " ".join(parts)
    plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", plain)
    plain = re.sub(r"`([^`]+)`", r"\1", plain)
    plain = re.sub(r"\*\*([^*]+)\*\*", r"\1", plain)
    plain = re.sub(r"\*([^*]+)\*", r"\1", plain)
    plain = re.sub(r"\s+", " ", plain).strip()
    text = plain or fallback
    return f"{text[:157].rstrip()}..." if len(text) > 160 else text


def build_seo_head(*, title: str, description: str, lang: str, page_path: str, en_path: str, id_path: str) -> str:
    """Builds SEO, Open Graph, Twitter Card, hreflang, and JSON-LD tags for `<head>`."""
    full_title = f"{title} — DjongPY"
    canonical_url = f"{SITE_BASE}/{page_path}"
    en_url = f"{SITE_BASE}/{en_path}"
    id_url = f"{SITE_BASE}/{id_path}"
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "SoftwareApplication",
                "name": "DjongPY",
                "applicationCategory": "DeveloperApplication",
                "operatingSystem": "Cross-platform",
                "url": f"{SITE_BASE}/",
                "codeRepository": REPO_URL,
                "license": "https://opensource.org/licenses/MIT",
                "programmingLanguage": "Python",
                "description": "Zero-dependency Python 3.11+ ASGI 3.0 full-stack framework with Zero-API RPC, SSR, reactive Signals, and offline-first support.",
            },
            {
                "@type": "TechArticle",
                "headline": full_title,
                "description": description,
                "url": canonical_url,
                "inLanguage": lang,
                "isPartOf": {
                    "@type": "WebSite",
                    "name": "DjongPY Documentation",
                    "url": f"{SITE_BASE}/",
                },
                "about": {
                    "@type": "SoftwareApplication",
                    "name": "DjongPY",
                },
            },
        ],
    }
    json_ld_script = json.dumps(json_ld, ensure_ascii=False).replace("<", "\\u003c")
    return "\n".join([
        f'  <meta name="description" content="{escape_html(description)}" />',
        f'  <link rel="canonical" href="{escape_html(canonical_url)}" />',
        f'  <link rel="alternate" hreflang="en" href="{escape_html(en_url)}" />',
        f'  <link rel="alternate" hreflang="id" href="{escape_html(id_url)}" />',
        f'  <link rel="alternate" hreflang="x-default" href="{escape_html(en_url)}" />',
        '  <meta property="og:type" content="article" />',
        f'  <meta property="og:title" content="{escape_html(full_title)}" />',
        f'  <meta property="og:description" content="{escape_html(description)}" />',
        f'  <meta property="og:url" content="{escape_html(canonical_url)}" />',
        '  <meta property="og:site_name" content="DjongPY" />',
        '  <meta name="twitter:card" content="summary" />',
        f'  <meta name="twitter:title" content="{escape_html(full_title)}" />',
        f'  <meta name="twitter:description" content="{escape_html(description)}" />',
        f'  <script type="application/ld+json">{json_ld_script}</script>',
    ])


def page_shell(*, title: str, lang: str, active_slug: str, body_html: str, prefix: str, description: str = "", extra_script: str = "") -> str:
    """Wraps rendered HTML in the shared sidebar, topbar, and pager layout."""
    is_id = lang == "id"
    lang_dir = "id/" if is_id else ""
    nav = "".join(
        f'<li><a href="{prefix}{lang_dir}{d["slug"]}.html" class="{"active" if d["slug"] == active_slug else ""}">'
        f'{escape_html(d["title_id"] if is_id else d["title"])}</a></li>'
        for d in DOCS
    )

    # Previous / next pager (only for real doc pages)
    idx = next((k for k, d in enumerate(DOCS) if d["slug"] == active_slug), -1)
    prev_doc = DOCS[idx - 1] if idx > 0 else None
    next_doc = DOCS[idx + 1] if 0 <= idx < len(DOCS) - 1 else None

    def card(doc: dict[str, str] | None, label: str, extra: str) -> str:
        if not doc:
            return "<span></span>"
        return (
            f'<a class="pager-card{extra}" href="{prefix}{lang_dir}{doc["slug"]}.html">'
            f'<span class="pager-label">{label}</span>'
            f'<span class="pager-title">{escape_html(doc["title_id"] if is_id else doc["title"])}</span></a>'
        )

    pager = (
        '<nav class="pager" aria-label="Page navigation">'
        + card(prev_doc, "Sebelumnya" if is_id else "Previous", "")
        + card(next_doc, "Selanjutnya" if is_id else "Next", " pager-next")
        + "</nav>"
    ) if idx >= 0 else ""

    # Language pills point at the same page in the other language (or index for Playground)
    if active_slug == "playground":
        en_href = f"{prefix}index.html"
        id_href = f"{prefix}id/index.html"
    else:
        en_href = f"{prefix}{active_slug}.html"
        id_href = f"{prefix}id/{active_slug}.html"
    playground_href = f"{prefix}playground.html"

    eco_pills = "".join(
        f'<a href="{ecosystem_url(item["repo"], is_id)}"'
        + (' class="eco-pill active" aria-current="page"' if item["name"] == CURRENT_FRAMEWORK else ' class="eco-pill" target="_blank" rel="noopener noreferrer"')
        + f'>{escape_html(item["name"])}</a>'
        for item in ECOSYSTEM
    )
    eco_switcher = (
        '<div class="eco-switcher">'
        f'<div class="nav-label">{"Ekosistem Djong" if is_id else "Djong Ecosystem"}</div>'
        f'<div class="eco-pills">{eco_pills}</div>'
        "</div>"
    )

    eco_heading = "Ekosistem Djong — Bahasa Lain" if is_id else "Djong Ecosystem — Other Languages"
    eco_cards = "".join(
        f'<a class="eco-card" href="{ecosystem_url(item["repo"], is_id)}" target="_blank" rel="noopener noreferrer">'
        f'<span class="eco-card-name">{escape_html(item["name"])}</span>'
        f'<span class="eco-card-stack">{escape_html(item["stack"])}</span></a>'
        for item in ECOSYSTEM
        if item["name"] != CURRENT_FRAMEWORK
    )
    eco_grid = (
        f'<section class="eco-section" aria-label="{escape_html(eco_heading)}">'
        f'<h2 class="eco-heading">{escape_html(eco_heading)}</h2>'
        f'<div class="eco-grid">{eco_cards}</div>'
        "</section>"
    )

    if active_slug == "playground":
        page_path = "playground.html"
        en_path = "playground.html"
        id_path = "id/getting-started.html"
    else:
        page_path = f"{lang_dir}{active_slug}.html"
        en_path = f"{active_slug}.html"
        id_path = f"id/{active_slug}.html"

    seo_head = build_seo_head(
        title=title,
        description=description or f"{title} documentation for DjongPY, a zero-dependency Python 3.11+ ASGI 3.0 framework.",
        lang=lang,
        page_path=page_path,
        en_path=en_path,
        id_path=id_path,
    )

    return f"""<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <link rel="icon" type="image/svg+xml" href="{prefix}assets/favicon.svg" />
  <title>{escape_html(title)} — DjongPY</title>
{seo_head}
  <style>{STYLE}</style>
</head>
<body>
  <aside>
    <a class="brand" href="{prefix}{lang_dir}index.html"><img src="{prefix}assets/djongpy-logo.svg" alt="DjongPY" /></a>
    <div class="nav-label">{"Dokumentasi" if is_id else "Documentation"}</div>
    <ul>{nav}</ul>
    {eco_switcher}
    <div class="sidebar-footer">
      <a href="{playground_href}">Playground</a>
      <a href="{REPO_URL}" target="_blank" rel="noopener noreferrer">GitHub Repository</a>
    </div>
  </aside>
  <main>
    <div class="topbar">
      <div class="topbar-title">DjongPY / {escape_html(title)}</div>
      <div class="topbar-actions">
        <a class="pill{'' if is_id else ' active'}" href="{en_href}">English</a>
        <a class="pill{' active' if is_id else ''}" href="{id_href}">Bahasa Indonesia</a>
        <a class="pill primary" href="{playground_href}">Playground</a>
      </div>
    </div>
    <article>{body_html}</article>
    {pager}
    {eco_grid}
  </main>
  <script>{COPY_SCRIPT}{extra_script}</script>
</body>
</html>"""


# Playground article (static HTML) explaining and linking to the live API Explorer
PLAYGROUND_BODY = """
<h1 id="playground">DjongPY Playground</h1>
<p>The playground talks to a DjongPY server you run locally. Start any example, then point the form below at it. The built-in API Explorer lives at <code>/__djong/docs</code> on that server (disabled when <code>DJONG_ENV=production</code>).</p>
<h2 id="run-a-server">1. Run a server</h2>
<div class="code-block"><div class="code-head"><span>bash</span><button type="button" class="copy-btn" onclick="copyCode(this)">Copy</button></div><pre><code>python examples/hello_rpc.py</code></pre></div>
<h2 id="open-the-explorer">2. Open the API Explorer</h2>
<p><a id="pg-docs-link" href="http://127.0.0.1:8000/__djong/docs" target="_blank" rel="noopener noreferrer">Open /__djong/docs</a> on the server below.</p>
<h2 id="call-an-rpc-action">3. Call an RPC action</h2>
<p>Browsers block cross-origin calls unless the server allows them. Add <code>app.use(cors())</code> to your app when testing from this page.</p>
<div class="field"><label for="pg-base">Server base URL</label><input id="pg-base" value="http://127.0.0.1:8000" /></div>
<div class="field"><label for="pg-action">Action name</label><input id="pg-action" value="todos.list" /></div>
<div class="field"><label for="pg-body">JSON payload</label><textarea id="pg-body">{}</textarea></div>
<button type="button" class="btn" id="pg-send">Send</button>
<div class="code-block"><div class="code-head"><span>response</span></div><pre><code id="pg-out">(no request sent yet)</code></pre></div>
"""

# Behavior for the playground form (plain fetch, no dependencies)
PLAYGROUND_SCRIPT = """
    (function () {
      var base = document.getElementById('pg-base');
      var link = document.getElementById('pg-docs-link');
      function sync() {
        var root = base.value.replace(/\\/+$/, '');
        link.href = root + '/__djong/docs';
      }
      base.addEventListener('input', sync);
      sync();
      document.getElementById('pg-send').addEventListener('click', function () {
        var out = document.getElementById('pg-out');
        var root = base.value.replace(/\\/+$/, '');
        var action = encodeURIComponent(document.getElementById('pg-action').value);
        out.textContent = 'Sending...';
        fetch(root + '/__djong/rpc/' + action, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: document.getElementById('pg-body').value || '{}'
        }).then(function (r) { return r.text(); })
          .then(function (t) { out.textContent = t; })
          .catch(function (e) { out.textContent = 'Request failed: ' + e.message + ' (is the server running with CORS enabled?)'; });
      });
    })();
"""


def build() -> None:
    """Builds the entire static site into `dist-site/`."""
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "id").mkdir(parents=True)
    (OUT / "assets").mkdir(parents=True)
    for asset in ("djongpy-logo.svg", "favicon.svg"):
        shutil.copy2(ROOT / "assets" / asset, OUT / "assets" / asset)

    for doc in DOCS:
        en_md = (ROOT / "docs" / f"{doc['slug']}.md").read_text(encoding="utf-8")
        id_md = (ROOT / "docs" / "id" / f"{doc['slug']}.md").read_text(encoding="utf-8")
        (OUT / f"{doc['slug']}.html").write_text(
            page_shell(
                title=doc["title"],
                lang="en",
                active_slug=doc["slug"],
                body_html=render_markdown(en_md),
                prefix="./",
                description=extract_description(en_md, f"{doc['title']} — DjongPY zero-dependency Python 3.11+ ASGI 3.0 framework documentation."),
            ),
            encoding="utf-8",
        )
        (OUT / "id" / f"{doc['slug']}.html").write_text(
            page_shell(
                title=doc["title_id"],
                lang="id",
                active_slug=doc["slug"],
                body_html=render_markdown(id_md),
                prefix="../",
                description=extract_description(id_md, f"{doc['title_id']} — Dokumentasi DjongPY, framework Python 3.11+ ASGI 3.0 tanpa dependensi."),
            ),
            encoding="utf-8",
        )

    # index.html defaults to getting-started in both languages
    shutil.copy2(OUT / "getting-started.html", OUT / "index.html")
    shutil.copy2(OUT / "id" / "getting-started.html", OUT / "id" / "index.html")

    # Playground page (English, linked from every page)
    (OUT / "playground.html").write_text(
        page_shell(
            title="Playground",
            lang="en",
            active_slug="playground",
            body_html=PLAYGROUND_BODY,
            prefix="./",
            description="Interactive DjongPY Playground for calling local Zero-API RPC actions and exploring /__djong/docs.",
            extra_script=PLAYGROUND_SCRIPT,
        ),
        encoding="utf-8",
    )

    # Emit GEO / SEO discovery artifacts: robots.txt, sitemap.xml, llms.txt
    robots_txt = "\n".join([
        "User-agent: *",
        "Allow: /",
        "",
        "User-agent: GPTBot",
        "Allow: /",
        "",
        "User-agent: OAI-SearchBot",
        "Allow: /",
        "",
        "User-agent: ClaudeBot",
        "Allow: /",
        "",
        "User-agent: PerplexityBot",
        "Allow: /",
        "",
        "User-agent: Google-Extended",
        "Allow: /",
        "",
        f"Sitemap: {SITE_BASE}/sitemap.xml",
        "",
    ])
    (OUT / "robots.txt").write_text(robots_txt, encoding="utf-8")

    sitemap_urls = [
        f"{SITE_BASE}/",
        f"{SITE_BASE}/id/",
        *(f"{SITE_BASE}/{d['slug']}.html" for d in DOCS),
        *(f"{SITE_BASE}/id/{d['slug']}.html" for d in DOCS),
        f"{SITE_BASE}/playground.html",
    ]
    sitemap_xml = "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        *(f"  <url><loc>{escape_html(u)}</loc></url>" for u in sitemap_urls),
        "</urlset>",
        "",
    ])
    (OUT / "sitemap.xml").write_text(sitemap_xml, encoding="utf-8")

    llms_txt = "\n".join([
        "# DjongPY",
        "",
        "> Zero-dependency Python 3.11+ ASGI 3.0 full-stack framework with Zero-API RPC, SSR, reactive Signals, offline-first support, and 20-year longevity architecture.",
        "",
        "- Dependencies: 0 third-party PyPI dependencies (pure Python 3.11+ standard library)",
        f"- Website: {SITE_BASE}/",
        f"- Repository: {REPO_URL}",
        "- Ecosystem Hub: https://sahabatservice.github.io/",
        "",
        "## Core Capabilities",
        "",
        "- Native ASGI 3.0 application server and HTTP routing using only the Python standard library",
        "- Zero-API RPC with built-in `/__djong/docs` interactive API Explorer",
        "- Server-Side Rendering (SSR), reactive Signals UI, and offline-first client support",
        "- Built-in backend batteries: SQLite, authentication, sessions, CORS, rate limiting, and security headers",
        "- Plugin architecture and 20-year longevity design",
        "",
        "## Documentation (English)",
        "",
        *(f"- [{d['title']}]({SITE_BASE}/{d['slug']}.html)" for d in DOCS),
        f"- [Playground]({SITE_BASE}/playground.html)",
        "",
        "## Documentation (Bahasa Indonesia)",
        "",
        *(f"- [{d['title_id']}]({SITE_BASE}/id/{d['slug']}.html)" for d in DOCS),
        "",
        "## Djong Ecosystem",
        "",
        "- [Djong Ecosystem Hub](https://sahabatservice.github.io/)",
        *(f"- [{item['name']}](https://sahabatservice.github.io/{item['repo']}/): {item['stack']}" for item in ECOSYSTEM),
        "",
    ])
    (OUT / "llms.txt").write_text(llms_txt, encoding="utf-8")

    print(f"[DjongPY] Static GitHub Pages site built in {OUT}")


if __name__ == "__main__":
    build()
