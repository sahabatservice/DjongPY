"""DjongPY CLI (`djongpy`) — scaffolding, generators, diagnostics, docs builder, and test runner."""

from __future__ import annotations

import os
import platform
import secrets
import subprocess
import sys
from pathlib import Path

from djongpy import __version__


def _write_if_missing(path: Path, content: str) -> None:
    """Writes `content` to `path` if the file does not already exist."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        print(f"[DjongPY] File already exists: {path}")
        return
    path.write_text(content, encoding="utf-8")
    print(f"[DjongPY] Created {path}")


def _cmd_create(args: list[str]) -> int:
    """Scaffolds a new DjongPY starter project in the target directory."""
    target = Path(args[0] if args else "my-djongpy-app")
    _write_if_missing(
        target / "app.py",
        'from djongpy import create_app, s\n\n'
        'app = create_app(name="My DjongPY App")\n'
        'app.load_routes("./routes")\n\n'
        '@app.action("hello", s.object({"name": s.string().min(1)}))\n'
        'def hello(data, ctx):\n'
        '    return {"message": f"Hello, {data[\'name\']}!"}\n\n'
        'if __name__ == "__main__":\n'
        '    app.listen(8000)\n',
    )
    _write_if_missing(
        target / "routes" / "index.py",
        'def GET(ctx):\n'
        '    ctx.page(title="My DjongPY App", body="<h1>Welcome to DjongPY</h1>")\n',
    )
    print(f"[DjongPY] Project scaffolded in {target}")
    return 0


def _cmd_make(kind: str, args: list[str]) -> int:
    """Generates a boilerplate route, model, controller, middleware, plugin, module, view, or test file."""
    if not args:
        print(f"Usage: djongpy make:{kind} <name>")
        return 1
    name = args[0].strip().lower().replace(" ", "_")
    title = name.capitalize()

    templates = {
        "route": (
            Path("routes") / f"{name}.py",
            f'def GET(ctx):\n    ctx.json({{"resource": "{name}", "items": []}})\n\n'
            f'def POST(ctx):\n    ctx.json({{"created": ctx.body}}, 201)\n',
        ),
        "model": (
            Path("models") / f"{name}_model.py",
            f'def migrate_{name}(sql):\n'
            f'    sql.migrate([{{"id": "001_{name}", "sql": "CREATE TABLE IF NOT EXISTS {name}s (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL);"}}])\n'
            f'    return sql.table("{name}s")\n',
        ),
        "controller": (
            Path("controllers") / f"{name}_controller.py",
            f'def register_{name}_controller(app):\n'
            f'    @app.get("/{name}s")\n'
            f'    def list_items(ctx):\n'
            f'        ctx.json({{"ok": True, "items": []}})\n',
        ),
        "middleware": (
            Path("middlewares") / f"{name}_middleware.py",
            f'def {name}_middleware():\n'
            f'    async def handle(ctx, next_fn):\n'
            f'        await next_fn()\n'
            f'    return handle\n',
        ),
        "plugin": (
            Path("plugins") / f"{name}_plugin.py",
            f'def {name}_plugin():\n'
            f'    def setup(app):\n'
            f'        app.get("/__{name}", lambda ctx: ctx.json({{"plugin": "{name}", "ok": True}}))\n'
            f'    return {{"name": "custom:{name}", "version": "0.1.0", "setup": setup}}\n',
        ),
        "module": (
            Path("modules") / name / "module.py",
            f'def {name}_module():\n'
            f'    def setup(app):\n'
            f'        app.get("/{name}", lambda ctx: ctx.json({{"module": "{name}", "status": "active"}}))\n'
            f'    return {{"name": "module:{name}", "version": "0.1.0", "setup": setup}}\n',
        ),
        "view": (
            Path("views") / f"{name}_view.py",
            f'from djongpy import escape_html, render_page\n\n\n'
            f'def render_{name}(title: str = "{title}") -> str:\n'
            f'    return render_page(title=title, body=f"<h1>{{escape_html(title)}}</h1>")\n',
        ),
        "test": (
            Path("tests") / f"test_{name}.py",
            f'import unittest\nfrom djongpy import create_app, create_test_client\n\n\n'
            f'class Test{title}(unittest.TestCase):\n'
            f'    def test_{name}_route(self):\n'
            f'        app = create_app()\n'
            f'        app.get("/{name}", lambda ctx: ctx.json({{"ok": True}}))\n'
            f'        res = create_test_client(app).get("/{name}")\n'
            f'        self.assertEqual(res.status, 200)\n',
        ),
    }

    if kind not in templates:
        print(f"[DjongPY] Unknown generator: make:{kind}")
        return 1
    out_path, content = templates[kind]
    _write_if_missing(out_path, content)
    return 0


def _cmd_info() -> int:
    """Prints DjongPY version, Python runtime, OS, and CPU information."""
    print(f"DjongPY v{__version__}")
    print(f"Python:   {sys.version.split()[0]}")
    print(f"OS:       {platform.system()} {platform.release()} ({platform.machine()})")
    print(f"CPUs:     {os.cpu_count()}")
    return 0


def _cmd_doctor() -> int:
    """Checks Python version compatibility and environment configuration health."""
    ok = True
    py_ver = sys.version_info
    print(f"[doctor] Python version: {py_ver.major}.{py_ver.minor}.{py_ver.micro} -> {'OK' if py_ver >= (3, 11) else 'UPGRADE (>=3.11)'}")
    if py_ver < (3, 11):
        ok = False
    secret_set = bool(os.environ.get("DJONG_SECRET"))
    print(f"[doctor] DJONG_SECRET:   {'configured' if secret_set else 'not set (fine for local dev; set in production)'}")
    print("[doctor] Dependencies:   0 external dependencies (OK)")
    return 0 if ok else 1


def _cmd_test() -> int:
    """Runs Python unittest discovery against the `tests` directory."""
    return subprocess.call([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"])


def _print_help() -> None:
    """Prints CLI usage instructions and available subcommands."""
    print(
        f"DjongPY CLI v{__version__} — Zero-dependency full-stack Python framework\n\n"
        "Usage: djongpy <command> [args]\n\n"
        "Commands:\n"
        "  create <dir>            Scaffold a new DjongPY project\n"
        "  dev <entry.py>          Run app in development mode\n"
        "  start <entry.py>        Run app in production mode (DJONG_ENV=production)\n"
        "  make:route <name>       Generate routes/<name>.py\n"
        "  make:model <name>       Generate models/<name>_model.py\n"
        "  make:controller <name>  Generate controllers/<name>_controller.py\n"
        "  make:middleware <name>  Generate middlewares/<name>_middleware.py\n"
        "  make:plugin <name>      Generate plugins/<name>_plugin.py\n"
        "  make:module <name>      Generate modules/<name>/module.py\n"
        "  make:test <name>        Generate tests/test_<name>.py\n"
        "  secret [bytes]          Generate a cryptographically secure hex secret\n"
        "  doctor                  Check Python version and environment health\n"
        "  info                    Show runtime and OS diagnostics\n"
        "  test                    Run unittest discovery on ./tests\n"
        "  build:docs              Build static bilingual GitHub Pages docs\n"
    )


def main(argv: list[str] | None = None) -> int:
    """Entry point for the `djongpy` command-line interface."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help", "help"):
        _print_help()
        return 0

    cmd, rest = args[0], args[1:]
    if cmd == "create":
        return _cmd_create(rest)
    if cmd.startswith("make:"):
        return _cmd_make(cmd.split(":", 1)[1], rest)
    if cmd == "secret":
        nbytes = int(rest[0]) if rest else 32
        print(secrets.token_hex(nbytes))
        return 0
    if cmd == "info":
        return _cmd_info()
    if cmd == "doctor":
        return _cmd_doctor()
    if cmd == "test":
        return _cmd_test()
    if cmd == "dev":
        entry = rest[0] if rest else "app.py"
        return subprocess.call([sys.executable, entry])
    if cmd == "start":
        entry = rest[0] if rest else "app.py"
        env = {**os.environ, "DJONG_ENV": "production"}
        return subprocess.call([sys.executable, entry], env=env)
    if cmd == "build:docs":
        return subprocess.call([sys.executable, "scripts/build_pages.py"])

    print(f"[DjongPY] Unknown command: {cmd}")
    _print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
