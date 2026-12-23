**Bahasa:** [English](../security-and-longevity.md) | **Bahasa Indonesia**

# Keamanan & Arsitektur 20 Tahun

## Pertahanan Berlapis Bawaan

- **Auto Security Headers (`auto_security=True`)**: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cross-Origin-Opener-Policy`.
- **Batas Ukuran Body**: Menolak payload berlebihan dengan `413 Payload Too Large`.
- **Sanitasi Key Berbahaya**: Menghapus `__proto__`, `prototype`, dan `constructor` dari JSON masuk.
- **CSRF & Rate Limiting**: Middleware `csrf_protection()` dan `rate_limit()` bawaan.
- **Proteksi Static Traversal & Symlink**: `serve_static()` memverifikasi path nyata dengan `os.path.realpath`.
- **Ekspor CSV Aman**: `to_csv()` menetralkan karakter formula spreadsheet (`=`, `+`, `-`, `@`).

## Ketahanan 20 Tahun

Dengan **0 external dependencies** dan standar **ASGI 3.0**, aplikasi `DjongPY` kebal terhadap breaking change ekosistem pihak ketiga dan portabel di berbagai server Python.

---

## Kontrol Keamanan Enterprise

`DjongPY` menyertakan lima kontrol keamanan tingkat enterprise yang dibangun murni di atas standard library Python (`ipaddress`, `secrets`, `hmac`, `hashlib`).

### 1. Pelindung SSRF (`is_safe_external_url`)

Validasi URL eksternal sebelum mengirim permintaan HTTP keluar dari server:

```python
from djongpy import is_safe_external_url

is_safe_external_url("https://api.example.com/hook")    # True
is_safe_external_url("http://localhost:8000/admin")     # False
is_safe_external_url("http://10.0.0.1/internal")        # False (RFC1918)
is_safe_external_url("http://169.254.169.254/latest/")  # False (metadata cloud)
is_safe_external_url("http://[::1]/")                   # False (loopback/privat IPv6)
```

Memblokir skema non-HTTP(S), `localhost` / `*.local`, loopback (`127.0.0.0/8`, `::1`), jaringan privat RFC1918, metadata cloud link-local (`169.254.169.254`), literal IPv4 desimal, serta rentang IPv6 privat/link-local/IPv4-mapped.

### 2. CSP + Nonce Per-Permintaan & HSTS (`secure_headers`)

Aktifkan `Content-Security-Policy` ketat dengan nonce kriptografis per permintaan (`ctx.state["csp_nonce"]`) dan `Strict-Transport-Security`:

```python
from djongpy import secure_headers

app.use(secure_headers(csp=True, hsts=True))

@app.get("/page")
async def page(ctx):
    nonce = ctx.state["csp_nonce"]
    ctx.html(f'<script nonce="{nonce}">console.log("ok")</script>')
```

Anda juga dapat memberikan string kebijakan CSP kustom dengan placeholder `{nonce}`.

### 3. Pencabutan Token (`jti`) & Penguncian Login Brute-Force (`DjongAuth`)

Token yang dibuat melalui `app.auth.sign_token()` otomatis membawa klaim `jti` unik. Cabut token saat logout/kompromi dan kunci percobaan login gagal berulang:

```python
token = app.auth.sign_token({"sub": "u1"}, ttl_seconds=3600)
app.auth.revoke_token(token)        # verify_token(token) sekarang mengembalikan None
app.auth.is_revoked(jti)            # True

# Penguncian brute-force (default: max_attempts=5, lockout_seconds=900)
if app.auth.is_locked_out(email):
    return ctx.json({"ok": False, "error": "Account temporarily locked"}, status=429)
app.auth.record_failed_login(email)
app.auth.reset_login_attempts(email)
```

### 4. Redaksi Rahasia Otomatis (`redact_secrets`)

Menyamarkan key sensitif (`password`, `secret`, `token`, `authorization`, `cookie`, `set-cookie`, `api_key`, `apikey`, `x-api-key`) secara rekursif menjadi `"[REDACTED]"` pada dict, list, dan tuple:

```python
from djongpy import redact_secrets

safe = redact_secrets({
    "user": "alice",
    "password": "s3cr3t",
    "headers": {"authorization": "Bearer abc", "api_key": "k_123"},
})
```

### 5. Webhook HMAC-SHA256 dengan Jendela Replay (`DjongWebhooks`)

Tandatangani, verifikasi, dan kirim webhook keluar dengan tanda tangan HMAC-SHA256, perbandingan constant-time, toleransi replay 300 detik, dan pemeriksaan SSRF:

```python
from djongpy import DjongWebhooks

hooks = DjongWebhooks(secret="whsec_live_123")
sig = hooks.sign(payload, timestamp=ts)
ok = hooks.verify(payload, sig, timestamp=ts, max_age_seconds=300)

# Memvalidasi URL tujuan melalui is_safe_external_url() kecuali allow_private_urls=True
hooks.send("https://partner.example.com/webhook", payload)
```
