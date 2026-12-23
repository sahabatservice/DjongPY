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

---

## Enterprise Security Controls

`DjongPY` includes five enterprise-grade security controls built exclusively on Python's standard library (`ipaddress`, `secrets`, `hmac`, `hashlib`).

### 1. SSRF Guard (`is_safe_external_url`)

Validate outbound URLs before making server-side HTTP calls:

```python
from djongpy import is_safe_external_url

is_safe_external_url("https://api.example.com/hook")    # True
is_safe_external_url("http://localhost:8000/admin")     # False
is_safe_external_url("http://10.0.0.1/internal")        # False (RFC1918)
is_safe_external_url("http://169.254.169.254/latest/")  # False (cloud metadata)
is_safe_external_url("http://[::1]/")                   # False (IPv6 loopback/private)
```

Blocks non-HTTP(S) schemes, `localhost` / `*.local`, loopback (`127.0.0.0/8`, `::1`), RFC1918 private networks, link-local cloud metadata (`169.254.169.254`), decimal-encoded IPv4 literals, and IPv6 private/link-local/IPv4-mapped ranges.

### 2. CSP + Per-Request Nonce & HSTS (`secure_headers`)

Configure strict `Content-Security-Policy` with per-request cryptographic nonces (`ctx.state["csp_nonce"]`) and `Strict-Transport-Security`:

```python
from djongpy import secure_headers

app.use(secure_headers(csp=True, hsts=True))

@app.get("/page")
async def page(ctx):
    nonce = ctx.state["csp_nonce"]
    ctx.html(f'<script nonce="{nonce}">console.log("ok")</script>')
```

Pass a custom policy string with `{nonce}` for tailored CSP directives.

### 3. Token Revocation (`jti`) & Brute-Force Login Lockout (`DjongAuth`)

Tokens signed via `app.auth.sign_token()` automatically include a unique `jti` claim. Revoke tokens on logout/compromise and lock out brute-force login attempts:

```python
token = app.auth.sign_token({"sub": "u1"}, ttl_seconds=3600)
app.auth.revoke_token(token)        # verify_token(token) now returns None
app.auth.is_revoked(jti)            # True

# Brute-force lockout (default: max_attempts=5, lockout_seconds=900)
if app.auth.is_locked_out(email):
    return ctx.json({"ok": False, "error": "Account temporarily locked"}, status=429)
app.auth.record_failed_login(email)
app.auth.reset_login_attempts(email)
```

### 4. Automatic Secret Redaction (`redact_secrets`)

Recursively mask sensitive keys (`password`, `secret`, `token`, `authorization`, `cookie`, `set-cookie`, `api_key`, `apikey`, `x-api-key`) with `"[REDACTED]"` in dicts, lists, and tuples:

```python
from djongpy import redact_secrets

safe = redact_secrets({
    "user": "alice",
    "password": "s3cr3t",
    "headers": {"authorization": "Bearer abc", "api_key": "k_123"},
})
# {"user": "alice", "password": "[REDACTED]", "headers": {"authorization": "[REDACTED]", "api_key": "[REDACTED]"}}
```

### 5. Webhooks HMAC-SHA256 with Replay Window (`DjongWebhooks`)

Sign, verify, and deliver outbound webhooks with HMAC-SHA256 signatures, constant-time comparison, a 300-second replay tolerance window, and SSRF validation:

```python
from djongpy import DjongWebhooks

hooks = DjongWebhooks(secret="whsec_live_123")
sig = hooks.sign(payload, timestamp=ts)
ok = hooks.verify(payload, sig, timestamp=ts, max_age_seconds=300)

# Validates destination via is_safe_external_url() unless allow_private_urls=True
hooks.send("https://partner.example.com/webhook", payload)
```
