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
