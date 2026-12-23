**Bahasa:** [English](../getting-started.md) | **Bahasa Indonesia**

# Memulai DjongPY

[![PyPI](https://img.shields.io/pypi/v/djongpy?style=flat-square&color=3775A9)](https://pypi.org/project/djongpy/)

`DjongPY` adalah framework Python full-stack reaktif yang zero-dependency dan batteries-included — cukup membutuhkan **Python >= 3.11**.

## Persyaratan

- **Python 3.11 atau lebih baru** (hanya memakai standard library bawaan Python).
- **0 external dependencies**.

## Instalasi

Pasang `djongpy` dari [PyPI](https://pypi.org/project/djongpy/) atau buat proyek baru secara langsung:

```bash
pip install djongpy
```

```bash
npx create-djong my-app --lang py
```

## 1. Membuat Project Baru

```bash
python -m djongpy.cli create my-app
cd my-app
python app.py
```

## 2. Referensi CLI

| Perintah | Deskripsi | Contoh |
| --- | --- | --- |
| `djongpy create <dir>` | Buat kerangka project DjongPY baru | `djongpy create blog-app` |
| `djongpy dev <entry.py>` | Jalankan aplikasi mode development | `djongpy dev app.py` |
| `djongpy start <entry.py>` | Jalankan mode produksi (`DJONG_ENV=production`) | `djongpy start app.py` |
| `djongpy make:route <name>` | Generate `routes/<name>.py` | `djongpy make:route users` |
| `djongpy make:model <name>` | Generate `models/<name>_model.py` | `djongpy make:model user` |
| `djongpy make:controller <name>` | Generate `controllers/<name>_controller.py` | `djongpy make:controller user` |
| `djongpy make:middleware <name>` | Generate `middlewares/<name>_middleware.py` | `djongpy make:middleware auth` |
| `djongpy make:plugin <name>` | Generate `plugins/<name>_plugin.py` | `djongpy make:plugin audit` |
| `djongpy make:module <name>` | Generate `modules/<name>/module.py` | `djongpy make:module billing` |
| `djongpy make:test <name>` | Generate `tests/test_<name>.py` | `djongpy make:test users` |
| `djongpy secret [bytes]` | Generate secret hex yang aman secara kriptografis | `djongpy secret 32` |
| `djongpy doctor` | Cek versi Python dan kesiapan environment | `djongpy doctor` |
| `djongpy info` | Tampilkan info Python, OS, dan CPU | `djongpy info` |
| `djongpy test` | Jalankan seluruh unit test di `./tests` | `djongpy test` |

## 3. Endpoint Bawaan

- `GET /__djong/health` — Status kesehatan aplikasi, uptime, route, dan daftar RPC action.
- `GET /__djong/client.js` — Micro-client reaktif zero-dependency (`signal`, `computed`, `effect`, `call`).
- `GET /__djong/docs` — API Explorer otomatis (nonaktif otomatis saat `DJONG_ENV=production`).
- `POST /__djong/rpc/<action>` — Endpoint Zero-API RPC otomatis untuk `@app.action(...)`.
- `POST /__djong/mcp` dan `GET /__djong/llms.txt` — Server MCP bawaan via `app.enable_mcp()`.

---

## Instalasi Berdasarkan Sistem Operasi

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
