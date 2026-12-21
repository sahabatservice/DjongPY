"""DjongPY example: file-based routing with index, [id], and [...slug] catch-all."""

from __future__ import annotations

import tempfile
from pathlib import Path

from djongpy import create_app


def build_demo_app(routes_root: Path):
    """Creates sample route files under `routes_root` and mounts them on a DjongApp."""
    (routes_root / "index.py").write_text(
        'def GET(ctx):\n'
        '    ctx.json({"page": "home", "routes": ["/", "/users/42", "/docs/guides/routing"]})\n',
        encoding="utf-8",
    )
    (routes_root / "users").mkdir(parents=True, exist_ok=True)
    (routes_root / "users" / "[id].py").write_text(
        'def GET(ctx):\n'
        '    ctx.json({"user_id": ctx.params["id"]})\n',
        encoding="utf-8",
    )
    (routes_root / "docs").mkdir(parents=True, exist_ok=True)
    (routes_root / "docs" / "[...slug].py").write_text(
        'def GET(ctx):\n'
        '    ctx.json({"doc_path": ctx.params["*"]})\n',
        encoding="utf-8",
    )

    app = create_app(name="DjongPY File Routing Demo")
    mounted = app.load_routes(routes_root)
    print(f"[File Routing Demo] Mounted routes: {mounted}")
    return app


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        demo_app = build_demo_app(Path(tmp))
        demo_app.listen(8000)
