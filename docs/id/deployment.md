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

## 4. Production Docker & Compose

Repositori ini menyertakan `Dockerfile` dan `docker-compose.yml` zero-dependency yang siap dipakai di produksi:

- **Runtime zero-dependency**: Menggunakan standard library `python:3.12-slim` tanpa langkah `pip install`.
- **Eksekusi non-root**: Membuat dan menjalankan proses sebagai pengguna sistem `djong` tanpa hak root (`USER djong`).
- **Konfigurasi produksi**: Menetapkan `DJONG_ENV=production`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONUNBUFFERED=1`, dan `PORT=8000`.
- **Healthcheck bawaan**: Memverifikasi `http://127.0.0.1:8000/__djong/health` setiap 30 detik memakai `urllib.request`.

Jalankan layanan dengan Docker Compose:

```bash
docker compose up --build -d
```

Periksa status kontainer dan log:

```bash
docker compose ps
docker compose logs -f
```
