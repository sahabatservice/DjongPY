**Languages:** **English** | [Bahasa Indonesia](./id/getting-started.md)

# Getting Started with DjongPY

[![PyPI](https://img.shields.io/pypi/v/djongpy?style=flat-square&color=3775A9)](https://pypi.org/project/djongpy/)

`DjongPY` is a zero-dependency, batteries-included full-stack reactive Python framework requiring only **Python >= 3.11**.

## Requirements

- **Python 3.11 or newer** (standard library only — `sqlite3`, `hashlib`, `hmac`, `asyncio`, `urllib`, `unittest`).
- **0 external dependencies**.

## Installation

Install `djongpy` from [PyPI](https://pypi.org/project/djongpy/) or scaffold a new application directly:

```bash
pip install djongpy
```

```bash
npx create-djong my-app --lang py
```

## 1. Scaffold a New Project

```bash
python -m djongpy.cli create my-app
cd my-app
python app.py
```

## 2. CLI Reference

| Command | Description | Example |
| --- | --- | --- |
| `djongpy create <dir>` | Scaffold a new DjongPY project | `djongpy create blog-app` |
| `djongpy dev <entry.py>` | Start app in development mode | `djongpy dev app.py` |
| `djongpy start <entry.py>` | Start app with `DJONG_ENV=production` | `djongpy start app.py` |
| `djongpy make:route <name>` | Generate `routes/<name>.py` | `djongpy make:route users` |
| `djongpy make:model <name>` | Generate `models/<name>_model.py` | `djongpy make:model user` |
| `djongpy make:controller <name>` | Generate `controllers/<name>_controller.py` | `djongpy make:controller user` |
| `djongpy make:middleware <name>` | Generate `middlewares/<name>_middleware.py` | `djongpy make:middleware auth` |
| `djongpy make:plugin <name>` | Generate `plugins/<name>_plugin.py` | `djongpy make:plugin audit` |
| `djongpy make:module <name>` | Generate `modules/<name>/module.py` | `djongpy make:module billing` |
| `djongpy make:test <name>` | Generate `tests/test_<name>.py` | `djongpy make:test users` |
| `djongpy secret [bytes]` | Generate cryptographically secure hex secret | `djongpy secret 32` |
| `djongpy doctor` | Check Python version and environment health | `djongpy doctor` |
| `djongpy info` | Print Python, OS, and CPU diagnostics | `djongpy info` |
| `djongpy test` | Run `unittest` discovery on `./tests` | `djongpy test` |

## 3. Built-in Endpoints

- `GET /__djong/health` — JSON health status, uptime, routes, and registered RPC actions.
- `GET /__djong/client.js` — Zero-dependency reactive micro-client (`signal`, `computed`, `effect`, `call`).
- `GET /__djong/docs` — Auto-generated API Explorer (automatically disabled when `DJONG_ENV=production`).
- `POST /__djong/rpc/<action>` — Automatic Zero-API RPC endpoint for `@app.action(...)`.
- `POST /__djong/mcp` and `GET /__djong/llms.txt` — Built-in MCP server enabled via `app.enable_mcp()`.

---

## Installation by Operating System

### Windows (PowerShell)
```powershell
winget install Python.Python.3.12
git clone https://github.com/sahabatservice/DjongPY.git
cd DjongPY
python -m djongpy.cli doctor
python -m djongpy.cli test
```

### macOS (Homebrew)
```bash
brew install python@3.12
git clone https://github.com/sahabatservice/DjongPY.git
cd DjongPY
python3 -m djongpy.cli doctor
python3 -m djongpy.cli test
```

### Linux (Ubuntu / Debian)
```bash
sudo apt-get update && sudo apt-get install -y python3 git
git clone https://github.com/sahabatservice/DjongPY.git
cd DjongPY
python3 -m djongpy.cli doctor
python3 -m djongpy.cli test
```
