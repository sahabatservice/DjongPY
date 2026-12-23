**Languages:** **English** | [Bahasa Indonesia](./id/deployment.md)

# Deployment Guide

## 1. Built-in Production Server

```bash
DJONG_ENV=production DJONG_SECRET=$(python -m djongpy.cli secret 32) python -m djongpy.cli start app.py
```

## 2. ASGI 3.0 Servers (Uvicorn / Hypercorn)

Because every `DjongApp` implements `__call__(scope, receive, send)`, you can run it directly on any ASGI server:

```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --workers 4
```

## 3. Docker (Zero `pip install`)

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
ENV DJONG_ENV=production
CMD ["python", "app.py"]
```

## 4. Production Docker & Compose

The repository ships a hardened, zero-dependency `Dockerfile` and `docker-compose.yml` for production workloads:

- **Zero-dependency runtime**: Uses `python:3.12-slim` standard library only with zero `pip install` steps.
- **Non-root execution**: Creates and runs as a dedicated unprivileged `djong` system user (`USER djong`).
- **Production environment**: Configures `DJONG_ENV=production`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONUNBUFFERED=1`, and `PORT=8000`.
- **Built-in healthcheck**: Verifies `http://127.0.0.1:8000/__djong/health` every 30 seconds using `urllib.request`.

Start the service with Docker Compose:

```bash
docker compose up --build -d
```

Check container status and logs:

```bash
docker compose ps
docker compose logs -f
```
