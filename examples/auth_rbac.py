"""DjongPY example: authentication, HMAC session cookies, TOTP, and RBAC."""

from __future__ import annotations

from djongpy import create_app, create_rbac, generate_totp, s, verify_totp

app = create_app(name="DjongPY Auth & RBAC Demo", secret="demo-dev-secret-change-me")

# Seed demo accounts using scrypt password hashing
USERS = {
    "admin": {"password_hash": app.auth.hash_password("admin123"), "role": "admin"},
    "viewer": {"password_hash": app.auth.hash_password("viewer123"), "role": "viewer"},
}
TOTP_SECRET = "JBSWY3DPEHPK3PXP"

rbac = create_rbac({
    "admin": ["*"],
    "viewer": ["reports.read"],
})


@app.post("/login")
def login(ctx):
    payload = s.object({
        "username": s.string().nonempty(),
        "password": s.string().nonempty(),
        "totp": s.string().optional(),
    }).parse(ctx.body or {})

    user = USERS.get(payload["username"])
    if not user or not app.auth.verify_password(payload["password"], user["password_hash"]):
        ctx.json({"ok": False, "error": "Invalid credentials"}, 401)
        return

    if payload.get("totp") and not verify_totp(TOTP_SECRET, payload["totp"]):
        ctx.json({"ok": False, "error": "Invalid TOTP code"}, 401)
        return

    token = app.auth.sign_token({"sub": payload["username"], "role": user["role"]}, ttl_seconds=3600)
    ctx.set_cookie(app.auth.session_cookie(token, max_age=3600))
    ctx.json({"ok": True, "user": payload["username"], "role": user["role"]})


@app.get("/reports", middlewares=[rbac["require"]("reports.read")])
def read_reports(ctx):
    ctx.json({"ok": True, "user": ctx.user, "reports": ["Q1", "Q2"]})


@app.delete("/reports/:id", middlewares=[rbac["require"]("reports.delete")])
def delete_report(ctx):
    ctx.json({"ok": True, "deleted": ctx.params["id"]})


if __name__ == "__main__":
    print(f"[Auth Demo] Current TOTP code: {generate_totp(TOTP_SECRET)}")
    app.listen(8000)
