# DjongPY zero-dependency production container
# Uses Python 3.12 standard library only with zero pip install required.

FROM python:3.12-slim

ENV DJONG_ENV=production \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PORT=8000

WORKDIR /app

# Create a dedicated non-root system user
RUN useradd --system --create-home --shell /usr/sbin/nologin djong

# Copy framework package and example application
COPY pyproject.toml ./
COPY djongpy ./djongpy
COPY examples/hello_rpc.py ./examples/hello_rpc.py

RUN chown -R djong:djong /app

USER djong

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/__djong/health', timeout=3).status == 200 else 1)"

CMD ["python", "examples/hello_rpc.py"]
