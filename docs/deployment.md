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
