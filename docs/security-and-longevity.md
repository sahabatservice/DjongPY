**Languages:** **English** | [Bahasa Indonesia](./id/security-and-longevity.md)

# Security & 20-Year Longevity Architecture

## Defense-in-Depth Defaults

- **Auto Security Headers (`auto_security=True`)**: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cross-Origin-Opener-Policy`.
- **Payload Size Guard**: Rejects oversized request bodies with `413 Payload Too Large`.
- **Prototype-Key Sanitization**: Strips `__proto__`, `prototype`, and `constructor` from parsed JSON payloads.
- **CSRF & Rate Limiting**: Built-in `csrf_protection()` and bounded `rate_limit()` middleware.
- **Static Traversal & Symlink Guard**: `serve_static()` normalizes Windows/POSIX paths and checks `os.path.realpath`.
- **Formula-Safe CSV**: `to_csv()` neutralizes `=`, `+`, `-`, `@` cell prefixes.

## 20-Year Longevity

Because `DjongPY` has **0 external dependencies** and implements standard **ASGI 3.0**, applications remain immune to supply-chain churn and run identically across Python versions and ASGI servers.
