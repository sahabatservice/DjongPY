"""Next.js-style file-based routing loader for Python route modules."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

HTTP_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


def _file_to_pattern(rel_path: Path) -> str:
    """Converts `routes/users/[id].py` or `routes/docs/[...slug].py` into URL patterns."""
    parts = list(rel_path.with_suffix("").parts)
    if parts and parts[-1] == "index":
        parts.pop()
    mapped: list[str] = []
    for part in parts:
        if part.startswith("[...") and part.endswith("]"):
            mapped.append("*")
        elif part.startswith("[") and part.endswith("]"):
            mapped.append(f":{part[1:-1]}")
        else:
            mapped.append(part)
    return "/" + "/".join(mapped)


def load_file_routes(app: Any, routes_dir: str | Path) -> list[str]:
    """Scans `routes_dir` recursively and registers HTTP handlers on `app`."""
    base = Path(routes_dir).resolve()
    if not base.exists():
        raise FileNotFoundError(f"Routes directory not found: {base}")

    loaded: list[str] = []
    # Sort so static routes register before dynamic/catch-all routes
    py_files = sorted(
        (p for p in base.rglob("*.py") if not p.name.startswith("_")),
        key=lambda p: ("[" in str(p), "[..." in str(p), str(p)),
    )

    for file_path in py_files:
        rel = file_path.relative_to(base)
        pattern = _file_to_pattern(rel)
        mod_name = "djongpy_route_" + "_".join(rel.with_suffix("").parts).replace("[", "_").replace("]", "_").replace(".", "_")
        spec = importlib.util.spec_from_file_location(mod_name, file_path)
        if not spec or not spec.loader:
            continue
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        found_method = False
        for method in HTTP_METHODS:
            fn = getattr(module, method, None)
            if callable(fn):
                app.route(method, pattern, fn)
                loaded.append(f"{method} {pattern}")
                found_method = True

        if not found_method:
            default_fn = getattr(module, "handler", None) or getattr(module, "page", None)
            if callable(default_fn):
                app.get(pattern, default_fn)
                loaded.append(f"GET {pattern}")

    return loaded
