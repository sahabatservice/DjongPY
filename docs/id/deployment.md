**Bahasa:** [English](../deployment.md) | **Bahasa Indonesia**

# Panduan Deployment

## 1. Server Produksi Bawaan

```bash
DJONG_ENV=production DJONG_SECRET=$(python -m djongpy.cli secret 32) python -m djongpy.cli start app.py
```

## 2. Server ASGI 3.0 (Uvicorn / Hypercorn)

Setiap `DjongApp` mendukung standar ASGI 3.0 secara langsung:

```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --workers 4
```

## 3. Docker (Tanpa `pip install`)

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
ENV DJONG_ENV=production
CMD ["python", "app.py"]
```
