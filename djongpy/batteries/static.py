"""Static file serving with cross-OS path-traversal and symlink escape protection."""

from __future__ import annotations

import mimetypes
import os
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote


def serve_static(url_prefix: str, directory: str | Path) -> Callable[..., Any]:
    """Serves static files from `directory` under `url_prefix` safely."""
    prefix = "/" + url_prefix.strip("/")
    root_real = os.path.realpath(str(directory))

    async def middleware(ctx: Any, next_fn: Callable[[], Any]) -> None:
        """Serves matching static files under `prefix` while blocking directory traversal."""
        if ctx.method not in ("GET", "HEAD"):
            await next_fn()
            return

        if "\x00" in ctx.raw_path:
            ctx.json({"ok": False, "error": "Forbidden path"}, 403)
            return

        raw_path = unquote(ctx.raw_path.split("?", 1)[0]).replace("\\", "/")
        if "\x00" in raw_path:
            ctx.json({"ok": False, "error": "Forbidden path"}, 403)
            return
        if raw_path != prefix and not raw_path.startswith(prefix + "/"):
            await next_fn()
            return

        rel = raw_path[len(prefix):].lstrip("/")
        if not rel or ".." in rel.split("/"):
            ctx.json({"ok": False, "error": "Forbidden path"}, 403)
            return

        candidate = os.path.realpath(os.path.join(root_real, rel))
        if not (candidate == root_real or candidate.startswith(root_real + os.sep)):
            ctx.json({"ok": False, "error": "Forbidden path"}, 403)
            return

        file_path = Path(candidate)
        if not file_path.is_file():
            await next_fn()
            return

        mime, _ = mimetypes.guess_type(str(file_path))
        ctx.res_headers["content-type"] = mime or "application/octet-stream"
        ctx.status = 200
        ctx.res_body = b"" if ctx.method == "HEAD" else file_path.read_bytes()
        ctx._sent = True

    return middleware
