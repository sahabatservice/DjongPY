"""Comprehensive zero-dependency test suite for DjongPY core, batteries, security, plugins, MCP, and ASGI."""

from __future__ import annotations

import asyncio
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

from djongpy import cli as djong_cli
from djongpy import (
    CircuitBreaker,
    CircuitBreakerOpenError,
    DjongAI,
    DjongAuth,
    DjongCache,
    DjongDB,
    DjongEvents,
    DjongI18n,
    DjongJobs,
    DjongSQLite,
    DjongWebhooks,
    LiveHub,
    OPCODE_CLOSE,
    OPCODE_PING,
    OPCODE_PONG,
    OPCODE_TEXT,
    build_close_frame,
    build_pong_frame,
    compute_accept_key,
    connect_database,
    cors,
    create_app,
    create_rbac,
    create_telemetry,
    create_test_client,
    csrf_protection,
    decode_frame,
    encode_frame,
    escape_html,
    format_sse,
    generate_totp,
    is_safe_external_url,
    load_env,
    logger,
    metrics_plugin,
    rate_limit,
    raw,
    redact_secrets,
    register_db_driver,
    s,
    secure_headers,
    to_csv,
    to_ndjson,
    verify_totp,
)


class TestDjongPYCore(unittest.TestCase):
    def test_routing_rpc_validation_and_health(self) -> None:
        app = create_app(name="Test App")

        @app.get("/users/:id")
        def get_user(ctx):
            ctx.json({"id": ctx.params["id"], "role": ctx.query.get("role")})

        @app.action("math.add", s.object({"a": s.number().int(), "b": s.number().int()}))
        def add(data, ctx):
            return {"sum": data["a"] + data["b"]}

        client = create_test_client(app)

        r1 = client.get("/users/42?role=admin")
        self.assertEqual(r1.status, 200)
        self.assertEqual(r1.json(), {"id": "42", "role": "admin"})
        # auto_security adds nosniff by default
        self.assertEqual(r1.headers.get("x-content-type-options"), "nosniff")

        r2 = client.rpc("math.add", {"a": 10, "b": 15})
        self.assertEqual(r2.status, 200)
        self.assertEqual(r2.json(), {"ok": True, "data": {"sum": 25}})

        r3 = client.rpc("math.add", {"a": "bad", "b": 1})
        self.assertEqual(r3.status, 400)
        self.assertFalse(r3.json()["ok"])

        health = client.get("/__djong/health")
        self.assertEqual(health.status, 200)
        self.assertEqual(health.json()["name"], "Test App")
        self.assertIn("math.add", health.json()["actions"])

    def test_lazy_batteries_and_client_js(self) -> None:
        app = create_app()
        self.assertIsNone(app._db)
        self.assertIsNone(app._sql)
        self.assertIsNone(app._auth)

        client = create_test_client(app)
        res = client.get("/__djong/client.js", headers={"accept-encoding": "gzip"})
        self.assertEqual(res.status, 200)
        self.assertEqual(res.headers.get("content-encoding"), "gzip")
        self.assertLess(len(res.body), 2048)

    def test_file_based_routing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.py").write_text('def GET(ctx): ctx.json({"page": "home"})\n', encoding="utf-8")
            (root / "users").mkdir()
            (root / "users" / "[id].py").write_text('def GET(ctx): ctx.json({"uid": ctx.params["id"]})\n', encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs" / "[...slug].py").write_text('def GET(ctx): ctx.json({"slug": ctx.params["*"]})\n', encoding="utf-8")

            app = create_app()
            loaded = app.load_routes(root)
            self.assertEqual(len(loaded), 3)

            client = create_test_client(app)
            self.assertEqual(client.get("/").json(), {"page": "home"})
            self.assertEqual(client.get("/users/99").json(), {"uid": "99"})
            self.assertEqual(client.get("/docs/a/b/c").json(), {"slug": "a/b/c"})

    def test_plugins_toggle_and_unplug(self) -> None:
        app = create_app(auto_security=False)
        teardown_called = {"count": 0}

        def setup(a):
            async def mw(ctx, nxt):
                ctx.res_headers["x-custom-plugin"] = "active"
                await nxt()

            a.use(mw, plugin_name="custom:tag")
            return lambda _: teardown_called.__setitem__("count", teardown_called["count"] + 1)

        app.plugin({"name": "custom:tag", "version": "1.0.0", "setup": setup})
        app.get("/ping", lambda ctx: ctx.json({"ok": True}))
        client = create_test_client(app)

        self.assertEqual(client.get("/ping").headers.get("x-custom-plugin"), "active")
        app.disable_plugin("custom:tag")
        self.assertIsNone(client.get("/ping").headers.get("x-custom-plugin"))
        app.enable_plugin("custom:tag")
        self.assertEqual(client.get("/ping").headers.get("x-custom-plugin"), "active")
        app.unplug("custom:tag")
        self.assertEqual(teardown_called["count"], 1)

    def test_mcp_and_llms_txt(self) -> None:
        app = create_app(name="MCP App")
        app.enable_mcp()

        @app.action("echo", s.object({"msg": s.string().min(1)}).describe("Echo a message"))
        def echo(data, ctx):
            return {"echoed": data["msg"]}

        client = create_test_client(app)
        self.assertIn("echo", client.get("/__djong/llms.txt").text)

        tools = client.post("/__djong/mcp", json_body={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
        self.assertEqual(tools["result"]["tools"][0]["name"], "echo")

        call_res = client.post(
            "/__djong/mcp",
            json_body={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "echo", "arguments": {"msg": "hi"}}},
        ).json()
        self.assertEqual(call_res["result"]["structuredContent"], {"echoed": "hi"})

    def test_asgi_3_interface(self) -> None:
        app = create_app()
        app.get("/asgi", lambda ctx: ctx.json({"portable": True}))

        sent = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(msg):
            sent.append(msg)

        scope = {"type": "http", "method": "GET", "path": "/asgi", "query_string": b"", "headers": []}
        asyncio.run(app(scope, receive, send))
        self.assertEqual(sent[0]["status"], 200)
        self.assertIn(b'"portable": true', sent[1]["body"])


class TestDjongPYBatteriesAndSecurity(unittest.TestCase):
    def test_sqlite_migrations_and_table_crud(self) -> None:
        sql = DjongSQLite(":memory:")
        migs = [{"id": "001_users", "sql": "CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT);"}]
        self.assertEqual(sql.migrate(migs), ["001_users"])
        self.assertEqual(sql.migrate(migs), [])  # idempotent

        users = sql.table("users")
        created = users.insert({"name": "Budi"})
        self.assertEqual(created["name"], "Budi")
        self.assertEqual(len(users.find_all()), 1)
        users.update_by_id(created["id"], {"name": "Siti"})
        self.assertEqual(users.find_one({"id": created["id"]})["name"], "Siti")
        users.delete_by_id(created["id"])
        self.assertEqual(len(users.find_all()), 0)
        sql.close()

    def test_db_adapters(self) -> None:
        mem = connect_database("memory://")
        self.assertIsInstance(mem, DjongSQLite)
        mem.close()

        register_db_driver("mockpg", lambda uri, opts: {"driver": "mockpg", "uri": uri})
        conn = connect_database("mockpg://localhost/db")
        self.assertEqual(conn["driver"], "mockpg")

        with self.assertRaises(ValueError):
            connect_database("unknown://localhost/db")

    def test_auth_totp_and_rbac(self) -> None:
        auth = DjongAuth("super-secret-key")
        hashed = auth.hash_password("P@ssw0rd!")
        self.assertTrue(auth.verify_password("P@ssw0rd!", hashed))
        self.assertFalse(auth.verify_password("wrong", hashed))

        token = auth.sign_token({"sub": "u1", "role": "admin"}, ttl_seconds=60)
        self.assertEqual(auth.verify_token(token)["sub"], "u1")

        code = generate_totp("JBSWY3DPEHPK3PXP", timestamp=1700000000)
        self.assertTrue(verify_totp("JBSWY3DPEHPK3PXP", code, timestamp=1700000000))

        rbac = create_rbac({"admin": ["*"], "viewer": ["read"]})
        self.assertTrue(rbac["can"]("admin", "delete"))
        self.assertFalse(rbac["can"]("viewer", "delete"))

    def test_security_csrf_rate_limit_static_and_body_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pub = Path(tmp)
            (pub / "hello.txt").write_text("hi", encoding="utf-8")

            app = create_app(max_body_bytes=64)
            app.use(csrf_protection())
            app.use(cors())
            app.use(rate_limit(window_seconds=60, max_requests=3))
            app.static("/public", pub)
            app.post("/submit", lambda ctx: ctx.json({"ok": True}))

            client = create_test_client(app)
            # Static works and blocks traversal
            self.assertEqual(client.get("/public/hello.txt").text, "hi")
            self.assertEqual(client.get("/public/%2e%2e/secret.txt").status, 403)
            # Cross-site POST blocked by CSRF (returns before rate_limit)
            res_csrf = client.post("/submit", json_body={"x": 1}, headers={"host": "example.com", "origin": "https://evil.test"})
            self.assertEqual(res_csrf.status, 403)
            # 3rd request allowed, 4th request hits rate limit (429)
            self.assertEqual(client.post("/submit", json_body={"x": 1}).status, 200)
            self.assertEqual(client.post("/submit", json_body={"x": 1}).status, 429)
            # Oversized body returns 413
            self.assertEqual(client.post("/submit", body="a" * 100).status, 413)

    def test_jobs_cache_i18n_events_ai_export_ssr_env(self) -> None:
        # Jobs with retry & priority
        jobs = DjongJobs()
        attempts = {"n": 0}
        order = []

        def flaky(payload):
            attempts["n"] += 1
            if attempts["n"] == 1:
                raise RuntimeError("transient")
            order.append(payload)
            return "ok"

        jobs.register("work", flaky)
        jobs.enqueue("work", "low", priority=1)
        jobs.enqueue("work", "high", priority=10)
        summary = jobs.run_sync()
        self.assertEqual(summary["processed"], 2)
        self.assertEqual(order[0], "high")

        # Cache
        cache = DjongCache(default_ttl=10)
        cache.set("k", 123)
        self.assertEqual(cache.get("k"), 123)

        # i18n
        i18n = DjongI18n("en", {"en": {"hi": "Hello {name}"}, "id": {"hi": "Halo {name}"}})
        self.assertEqual(i18n.t("hi", i18n.resolve_locale(accept_language="id-ID,en;q=0.8"), {"name": "Nusa"}), "Halo Nusa")

        # Events
        bus = DjongEvents()
        seen = []
        bus.on("user.*", lambda ev, p: seen.append((ev, p)))
        bus.emit("user.created", {"id": 1})
        self.assertEqual(seen, [("user.created", {"id": 1})])

        # AI with mock transport
        ai = DjongAI(api_key="test-key")
        reply = ai.chat([{"role": "user", "content": "hi"}], transport=lambda url, p, h: {"ok": True, "url": url})
        self.assertTrue(reply["ok"])

        # CSV formula injection guard & NDJSON
        csv_text = to_csv([{"name": "=SUM(A1:A2)", "val": 10}])
        self.assertIn("'=SUM(A1:A2)", csv_text)
        self.assertEqual(to_ndjson([{"a": 1}]).strip(), '{"a": 1}')

        # SSR escaping & raw()
        self.assertEqual(escape_html("<script>"), "&lt;script&gt;")
        self.assertEqual(escape_html(raw("<b>ok</b>")), "<b>ok</b>")

        # DjongDB reactive JSON store & load_env
        db = DjongDB()
        rec = db.insert("items", {"name": "kapal"})
        self.assertEqual(db.get("items", rec["id"])["name"], "kapal")

        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text('DJONG_DEMO_KEY="value123"\n', encoding="utf-8")
            loaded = load_env(env_file)
            self.assertEqual(loaded["DJONG_DEMO_KEY"], "value123")

    def test_jobs_pause_resume_and_dlq(self) -> None:
        jobs = DjongJobs()
        ran = []

        def ok_job(payload):
            ran.append(payload)
            return payload

        def always_fail(payload):
            raise RuntimeError("permanent failure")

        jobs.register("ok", ok_job)
        jobs.register("fail", always_fail)

        jobs.enqueue("ok", "first")
        jobs.enqueue("fail", "bad", max_retries=1)
        jobs.enqueue("missing_handler", "ghost")

        # While paused, process_all() must not drain any jobs
        jobs.pause()
        self.assertTrue(jobs.paused)
        paused_summary = jobs.run_sync()
        self.assertEqual(paused_summary, {"processed": 0, "failed": 0, "dlq": 0})
        self.assertEqual(ran, [])

        # After resume(), valid jobs run and failing/unknown jobs land in DLQ
        jobs.resume()
        self.assertFalse(jobs.paused)
        resumed_summary = jobs.run_sync()
        self.assertEqual(resumed_summary, {"processed": 1, "failed": 2, "dlq": 2})
        self.assertEqual(ran, ["first"])
        self.assertEqual(len(jobs.dlq), 2)
        dlq_names = {entry["name"] for entry in jobs.dlq}
        self.assertEqual(dlq_names, {"fail", "missing_handler"})

    def test_cli_generators_doctor_and_secret(self) -> None:
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            try:
                os.chdir(tmp_path)

                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    self.assertEqual(djong_cli.main(["make:route", "items"]), 0)
                    self.assertEqual(djong_cli.main(["make:model", "item"]), 0)
                    self.assertEqual(djong_cli.main(["make:view", "dashboard"]), 0)
                    self.assertEqual(djong_cli.main(["doctor"]), 0)

                self.assertTrue((tmp_path / "routes" / "items.py").is_file())
                self.assertTrue((tmp_path / "models" / "item_model.py").is_file())
                self.assertTrue((tmp_path / "views" / "dashboard_view.py").is_file())
                self.assertIn("0 external dependencies", buf.getvalue())

                secret_buf = io.StringIO()
                with contextlib.redirect_stdout(secret_buf):
                    self.assertEqual(djong_cli.main(["secret", "16"]), 0)
                secret_val = secret_buf.getvalue().strip()
                self.assertEqual(len(secret_val), 32)
                int(secret_val, 16)  # valid hexadecimal string
            finally:
                os.chdir(orig_cwd)

    def test_ssrf_guard_and_ai_url_protection(self) -> None:
        self.assertTrue(is_safe_external_url("https://api.openai.com/v1/chat/completions"))
        self.assertTrue(is_safe_external_url("http://93.184.216.34/webhook"))

        blocked_urls = [
            "",
            "file:///etc/passwd",
            "ftp://example.com/resource",
            "http://localhost:8000/secret",
            "https://internal.local/api",
            "http://127.0.0.1:8080/admin",
            "http://[::1]/admin",
            "http://10.0.0.1/internal",
            "http://172.16.0.5/internal",
            "http://192.168.1.10/router",
            "http://169.254.169.254/latest/meta-data/",
            "http://0.0.0.0/",
            "http://224.0.0.1/",
            "http://240.0.0.1/",
            "http://[::ffff:127.0.0.1]/",
        ]
        for url in blocked_urls:
            self.assertFalse(is_safe_external_url(url), f"Expected URL to be blocked: {url}")

        local_ai = DjongAI(api_key="test-key", base_url="http://169.254.169.254/v1")
        with self.assertRaises(ValueError):
            local_ai.chat([{"role": "user", "content": "hi"}], transport=lambda u, p, h: {"ok": True})

        allowed = local_ai.chat(
            [{"role": "user", "content": "hi"}],
            transport=lambda u, p, h: {"ok": True, "url": u},
            allow_private_urls=True,
        )
        self.assertTrue(allowed["ok"])

    def test_secure_headers_csp_nonce_and_hsts(self) -> None:
        # Dynamic per-request nonce + HSTS
        app = create_app(auto_security=False)
        app.use(secure_headers(csp=True, hsts=True))
        app.get("/page", lambda ctx: ctx.json({"nonce": ctx.state.get("csp_nonce")}))

        client = create_test_client(app)
        r1 = client.get("/page")
        r2 = client.get("/page")
        nonce1 = r1.json()["nonce"]
        nonce2 = r2.json()["nonce"]

        self.assertTrue(nonce1)
        self.assertNotEqual(nonce1, nonce2)
        self.assertIn(f"'nonce-{nonce1}'", r1.headers.get("content-security-policy", ""))
        self.assertEqual(
            r1.headers.get("strict-transport-security"),
            "max-age=31536000; includeSubDomains",
        )
        self.assertEqual(r1.headers.get("x-content-type-options"), "nosniff")

        # Static custom CSP string
        app2 = create_app(auto_security=False)
        app2.use(secure_headers(csp="default-src 'none'"))
        app2.get("/strict", lambda ctx: ctx.text("ok"))
        r3 = create_test_client(app2).get("/strict")
        self.assertEqual(r3.headers.get("content-security-policy"), "default-src 'none'")
        self.assertIsNone(r3.headers.get("strict-transport-security"))

    def test_auth_token_revocation_and_bruteforce_lockout(self) -> None:
        auth = DjongAuth("revocation-secret")
        tok1 = auth.sign_token({"sub": "u1"}, ttl_seconds=120)
        tok2 = auth.sign_token({"sub": "u2"}, ttl_seconds=120)

        claims1 = auth.verify_token(tok1)
        claims2 = auth.verify_token(tok2)
        self.assertIsNotNone(claims1)
        self.assertIsNotNone(claims2)
        self.assertIn("jti", claims1)
        self.assertNotEqual(claims1["jti"], claims2["jti"])

        # Revoke by full token
        self.assertTrue(auth.revoke_token(tok1))
        self.assertTrue(auth.is_revoked(claims1["jti"]))
        self.assertIsNone(auth.verify_token(tok1))

        # Revoke by raw jti
        self.assertTrue(auth.revoke_token(claims2["jti"]))
        self.assertTrue(auth.is_revoked(claims2["jti"]))
        self.assertIsNone(auth.verify_token(tok2))

        # Brute-force lockout (default max_attempts=5, lockout_seconds=900)
        key = "user:alice@example.com"
        for i in range(4):
            self.assertEqual(auth.record_failed_login(key), i + 1)
            self.assertFalse(auth.is_locked_out(key))
        self.assertEqual(auth.record_failed_login(key), 5)
        self.assertTrue(auth.is_locked_out(key))

        auth.reset_login_attempts(key)
        self.assertFalse(auth.is_locked_out(key))

        # Lockout auto-expires when lockout_seconds elapses
        short_auth = DjongAuth("short-secret", max_attempts=2, lockout_seconds=0)
        short_auth.record_failed_login("ip:1.2.3.4")
        short_auth.record_failed_login("ip:1.2.3.4")
        self.assertFalse(short_auth.is_locked_out("ip:1.2.3.4"))

    def test_secret_redaction_and_logger_middleware(self) -> None:
        raw_data = {
            "user": "alice",
            "password": "s3cr3t-password",
            "nested": {
                "api_key": "k-123",
                "apikey": "k-456",
                "x-api-key": "k-789",
                "Authorization": "Bearer abc",
                "Cookie": "sid=xyz",
                "Set-Cookie": "sid=xyz; HttpOnly",
                "client_secret": "shh",
                "access_token": "tok-1",
                "safe_field": "visible",
            },
            "items": [{"token": "t-1", "name": "ok"}],
            "pair": ({"secret": "hidden"}, "keep"),
        }
        redacted = redact_secrets(raw_data)
        self.assertEqual(redacted["user"], "alice")
        self.assertEqual(redacted["password"], "[REDACTED]")
        self.assertEqual(redacted["nested"]["api_key"], "[REDACTED]")
        self.assertEqual(redacted["nested"]["apikey"], "[REDACTED]")
        self.assertEqual(redacted["nested"]["x-api-key"], "[REDACTED]")
        self.assertEqual(redacted["nested"]["Authorization"], "[REDACTED]")
        self.assertEqual(redacted["nested"]["Cookie"], "[REDACTED]")
        self.assertEqual(redacted["nested"]["Set-Cookie"], "[REDACTED]")
        self.assertEqual(redacted["nested"]["client_secret"], "[REDACTED]")
        self.assertEqual(redacted["nested"]["access_token"], "[REDACTED]")
        self.assertEqual(redacted["nested"]["safe_field"], "visible")
        self.assertEqual(redacted["items"][0]["token"], "[REDACTED]")
        self.assertEqual(redacted["items"][0]["name"], "ok")
        self.assertEqual(redacted["pair"][0]["secret"], "[REDACTED]")
        self.assertEqual(redacted["pair"][1], "keep")

        # Verify logger() applies redact_secrets to headers and extra data
        entries = []
        app = create_app(auto_security=False)
        app.use(
            logger(
                sink=entries.append,
                include_headers=True,
                extra=lambda ctx: {"password": "pw", "request_id": "req-1"},
            )
        )
        app.get("/log-test", lambda ctx: ctx.json({"ok": True}))
        client = create_test_client(app)
        res = client.get(
            "/log-test",
            headers={"Authorization": "Bearer supersecret", "X-API-Key": "secret-key", "X-Trace": "t-1"},
        )
        self.assertEqual(res.status, 200)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["headers"]["authorization"], "[REDACTED]")
        self.assertEqual(entries[0]["headers"]["x-api-key"], "[REDACTED]")
        self.assertEqual(entries[0]["headers"]["x-trace"], "t-1")
        self.assertEqual(entries[0]["extra"]["password"], "[REDACTED]")
        self.assertEqual(entries[0]["extra"]["request_id"], "req-1")

    def test_webhooks_hmac_signing_replay_window_and_ssrf(self) -> None:
        wh = DjongWebhooks("whsec_test_secret")
        payload = {"event": "order.paid", "amount": 25000}
        ts = 1_700_000_000

        sig = wh.sign(payload, timestamp=ts)
        self.assertTrue(sig.startswith("sha256="))
        self.assertTrue(wh.verify(payload, sig, ts, max_age_seconds=300, now=ts + 100))

        # Tampered payload or signature must fail
        self.assertFalse(wh.verify({"event": "order.paid", "amount": 1}, sig, ts, max_age_seconds=300, now=ts + 10))
        self.assertFalse(wh.verify(payload, "sha256=deadbeef", ts, max_age_seconds=300, now=ts + 10))
        self.assertFalse(DjongWebhooks("other_secret").verify(payload, sig, ts, max_age_seconds=300, now=ts + 10))

        # Replay window enforcement (stale past and far future rejected)
        self.assertFalse(wh.verify(payload, sig, ts, max_age_seconds=300, now=ts + 301))
        self.assertFalse(wh.verify(payload, sig, ts, max_age_seconds=300, now=ts - 301))

        # send() enforces SSRF guard by default
        with self.assertRaises(ValueError):
            wh.send("http://169.254.169.254/hook", payload, transport=lambda u, b, h: {"ok": True})
        with self.assertRaises(ValueError):
            wh.send("http://localhost:9000/hook", payload, transport=lambda u, b, h: {"ok": True})

        # send() signs and delivers to public URL
        captured = {}

        def mock_transport(url, body, headers):
            captured["url"] = url
            captured["body"] = body
            captured["headers"] = headers
            return {"status": 200}

        result = wh.send("https://hooks.example.com/events", payload, transport=mock_transport, timestamp=ts)
        self.assertEqual(result["status"], 200)
        self.assertTrue(
            wh.verify(
                captured["body"],
                captured["headers"]["X-Djong-Signature"],
                captured["headers"]["X-Djong-Timestamp"],
                max_age_seconds=300,
                now=ts,
            )
        )

        # allow_private_urls=True permits local testing endpoints
        local_res = wh.send(
            "http://127.0.0.1:9000/hook",
            payload,
            transport=mock_transport,
            allow_private_urls=True,
            timestamp=ts,
        )
        self.assertEqual(local_res["status"], 200)

    def test_live_sse_hub_and_endpoint(self) -> None:
        frame = format_sse("message", {"text": "hello"}, event_id="42", retry_ms=3000)
        self.assertIn("id: 42\n", frame)
        self.assertIn("retry: 3000\n", frame)
        self.assertIn("event: message\n", frame)
        self.assertIn('data: {"text": "hello"}\n\n', frame)

        hub = LiveHub()
        received = []
        sub_id = hub.subscribe("chat", received.append)
        self.assertEqual(hub.subscriber_count("chat"), 1)
        notified = hub.publish("chat", "msg", {"user": "ayu"})
        self.assertEqual(notified, 1)
        self.assertEqual(len(received), 1)
        self.assertIn("event: msg\n", received[0])
        self.assertTrue(hub.unsubscribe("chat", sub_id))
        self.assertEqual(hub.subscriber_count("chat"), 0)

        # Lazy app.live / ctx.live and GET /__djong/live SSE endpoint
        app = create_app(name="Live App")
        self.assertIsNone(app._live)

        @app.post("/broadcast")
        def broadcast(ctx):
            ctx.live.publish("news", "alert", {"title": "update"})
            ctx.json({"ok": True})

        client = create_test_client(app)
        self.assertEqual(client.post("/broadcast").status, 200)
        self.assertIsNotNone(app._live)

        sse = client.get("/__djong/live?channel=news")
        self.assertEqual(sse.status, 200)
        self.assertIn("text/event-stream", sse.headers.get("content-type", ""))
        self.assertEqual(sse.headers.get("cache-control"), "no-cache")
        self.assertIn("event: connected\n", sse.text)
        self.assertIn("event: alert\n", sse.text)
        self.assertIn('"title": "update"', sse.text)

    def test_websocket_rfc6455_handshake_and_frames(self) -> None:
        # Official RFC 6455 Section 4.2.2 test vector
        self.assertEqual(
            compute_accept_key("dGhlIHNhbXBsZSBub25jZQ=="),
            "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=",
        )

        # Unmasked text frame
        raw_text = encode_frame("Hello DjongPY", opcode=OPCODE_TEXT)
        dec_text = decode_frame(raw_text)
        self.assertTrue(dec_text["fin"])
        self.assertEqual(dec_text["opcode"], OPCODE_TEXT)
        self.assertFalse(dec_text["masked"])
        self.assertEqual(dec_text["text"], "Hello DjongPY")

        # Masked text frame with explicit 4-byte masking key
        masked = encode_frame("secret msg", opcode=OPCODE_TEXT, mask=True, mask_key=b"\x12\x34\x56\x78")
        dec_masked = decode_frame(masked)
        self.assertTrue(dec_masked["masked"])
        self.assertEqual(dec_masked["text"], "secret msg")

        # Extended 16-bit payload length (> 125 bytes)
        long_msg = "x" * 300
        dec_long = decode_frame(encode_frame(long_msg, opcode=OPCODE_TEXT, mask=True))
        self.assertEqual(dec_long["text"], long_msg)

        # Control frames: PING, PONG, CLOSE
        dec_ping = decode_frame(encode_frame(b"hb", opcode=OPCODE_PING))
        self.assertEqual(dec_ping["opcode"], OPCODE_PING)
        self.assertEqual(dec_ping["payload"], b"hb")

        dec_pong = decode_frame(build_pong_frame(b"hb"))
        self.assertEqual(dec_pong["opcode"], OPCODE_PONG)
        self.assertEqual(dec_pong["payload"], b"hb")

        dec_close = decode_frame(build_close_frame(1000, "normal closure"))
        self.assertEqual(dec_close["opcode"], OPCODE_CLOSE)
        self.assertEqual(dec_close["close_code"], 1000)
        self.assertEqual(dec_close["close_reason"], "normal closure")

        with self.assertRaises(ValueError):
            decode_frame(b"\x81")

    def test_telemetry_prometheus_and_metrics_endpoint(self) -> None:
        # Standalone telemetry collector
        tel = create_telemetry()
        empty_prom = tel["render_prometheus"]()
        self.assertIn("djong_http_requests_total 0", empty_prom)
        self.assertIn("djong_http_errors_total 0", empty_prom)
        self.assertIn("djong_http_duration_ms_sum", empty_prom)

        # Integrated via app.enable_telemetry()
        app = create_app(name="Metrics App")
        app.enable_telemetry()
        app.get("/ok", lambda ctx: ctx.json({"ok": True}))
        app.get("/fail", lambda ctx: ctx.json({"ok": False}, status=500))

        client = create_test_client(app)
        self.assertEqual(client.get("/ok").status, 200)
        self.assertEqual(client.get("/ok").status, 200)
        self.assertEqual(client.get("/fail").status, 500)
        self.assertEqual(client.get("/missing").status, 404)

        metrics = client.get("/__djong/metrics")
        self.assertEqual(metrics.status, 200)
        self.assertIn("text/plain", metrics.headers.get("content-type", ""))
        self.assertIn("djong_http_requests_total 4", metrics.text)
        self.assertIn("djong_http_errors_total 2", metrics.text)
        self.assertIn("djong_http_duration_ms_sum ", metrics.text)

        # Unplugging metrics_plugin disables the endpoint
        self.assertTrue(app.unplug("djong:metrics"))
        self.assertEqual(client.get("/__djong/metrics").status, 404)

        # Re-installing via metrics_plugin() directly works
        app.plugin(metrics_plugin())
        self.assertEqual(client.get("/__djong/metrics").status, 200)

    def test_circuit_breaker_sync_and_async(self) -> None:
        now = {"t": 100.0}
        cb = CircuitBreaker(failure_threshold=2, reset_timeout=10.0, clock=lambda: now["t"])

        self.assertEqual(cb.state, CircuitBreaker.CLOSED)
        self.assertEqual(cb.execute(lambda: "ok"), "ok")

        def boom():
            raise RuntimeError("downstream down")

        with self.assertRaises(RuntimeError):
            cb.execute(boom)
        self.assertEqual(cb.state, CircuitBreaker.CLOSED)

        with self.assertRaises(RuntimeError):
            cb.execute(boom)
        self.assertEqual(cb.state, CircuitBreaker.OPEN)

        # Rejects immediately while OPEN
        with self.assertRaises(CircuitBreakerOpenError):
            cb.execute(lambda: "should not run")

        # Advances past reset_timeout -> HALF_OPEN
        now["t"] += 10.0
        self.assertEqual(cb.state, CircuitBreaker.HALF_OPEN)

        # Failure in HALF_OPEN re-opens circuit
        with self.assertRaises(RuntimeError):
            cb.execute(boom)
        self.assertEqual(cb.state, CircuitBreaker.OPEN)

        # Advance again and succeed with async callable -> CLOSED
        now["t"] += 10.0
        self.assertEqual(cb.state, CircuitBreaker.HALF_OPEN)

        async def async_ok(x: int) -> int:
            return x * 2

        res = asyncio.run(cb.execute(async_ok, 21))
        self.assertEqual(res, 42)
        self.assertEqual(cb.state, CircuitBreaker.CLOSED)
        self.assertEqual(cb.failure_count, 0)

    def test_visual_studio_ui_and_production_gate(self) -> None:
        app = create_app(name="Studio Demo")
        app.use_defaults({"security": True, "rate_limit": False})
        app.get("/items/:id", lambda ctx: ctx.json({"id": ctx.params["id"]}))
        app.action("items.create", handler=lambda data, ctx: {"created": True})

        client = create_test_client(app)
        res = client.get("/__djong/studio")
        self.assertEqual(res.status, 200)
        self.assertIn("text/html", res.headers.get("content-type", ""))
        self.assertIn("Studio Demo Studio", res.text)
        self.assertIn("/items/:id", res.text)
        self.assertIn("items.create", res.text)
        self.assertIn("djong:security", res.text)
        self.assertIn("Health", res.text)

        # Production gate returns 404
        prev_env = os.environ.get("DJONG_ENV")
        try:
            os.environ["DJONG_ENV"] = "production"
            prod_res = client.get("/__djong/studio")
            self.assertEqual(prod_res.status, 404)
            self.assertFalse(prod_res.json()["ok"])
        finally:
            if prev_env is None:
                os.environ.pop("DJONG_ENV", None)
            else:
                os.environ["DJONG_ENV"] = prev_env

    def test_security_hardening_sqli_nullbyte_crlf_ssrf_and_500(self) -> None:
        # 1. SQLite identifier validation rejects SQLi and trailing newline bypass
        sql = DjongSQLite(":memory:")
        with self.assertRaises(ValueError):
            sql.table("users\n")
        with self.assertRaises(ValueError):
            sql.table("users; DROP TABLE users;--")
        sql.close()

        # 2. Static file serving rejects null bytes with 403 instead of crashing with 500
        with tempfile.TemporaryDirectory() as tmp:
            pub = Path(tmp)
            (pub / "ok.txt").write_text("safe", encoding="utf-8")
            app = create_app()
            app.static("/assets", pub)
            client = create_test_client(app)
            self.assertEqual(client.get("/assets/ok.txt%00.png").status, 403)
            self.assertEqual(client.get("/assets/ok.txt\x00.png").status, 403)

        # 3. Unhandled 500 errors return generic message without leaking internal exception text
        app_err = create_app()

        @app_err.get("/boom")
        def boom(ctx):
            raise RuntimeError("secret database password leaked")

        res_err = create_test_client(app_err).get("/boom")
        self.assertEqual(res_err.status, 500)
        self.assertEqual(res_err.json(), {"ok": False, "error": "Internal server error"})
        self.assertNotIn("secret database password", res_err.text)

        # 4. CRLF header & cookie injection blocked
        with self.assertRaises(ValueError):
            DjongAuth.session_cookie("tok\r\nX-Injected: 1")

        app_crlf = create_app()

        @app_crlf.get("/crlf")
        def crlf_route(ctx):
            ctx.res_headers["x-evil"] = "val\r\nSet-Cookie: hacked=1"
            ctx.res_headers["x-safe"] = "ok"
            ctx.text("done")

        res_crlf = create_test_client(app_crlf).get("/crlf")
        self.assertNotIn("x-evil", res_crlf.headers)
        self.assertEqual(res_crlf.headers.get("x-safe"), "ok")

        # 5. SSRF blocks shorthand, octal, hex IPv4 and control chars
        for unsafe_url in (
            "http://127.1/admin",
            "http://0177.0.0.1/admin",
            "http://0x7f000001/admin",
            "http://metadata.google.internal/computeMetadata/v1/",
            "https://example.com/\r\nX-Injected: 1",
        ):
            self.assertFalse(is_safe_external_url(unsafe_url), f"Expected blocked: {unsafe_url}")

        # 6. SSR page state escapes < and > to prevent </script> breakout
        app_ssr = create_app()
        app_ssr.get("/page", lambda ctx: ctx.page(title="T", body="", state={"x": "</script><script>alert(1)</script>"}))
        page_res = create_test_client(app_ssr).get("/page")
        self.assertNotIn("</script><script>", page_res.text)
        self.assertIn("\\u003c/script\\u003e", page_res.text)


if __name__ == "__main__":
    unittest.main()
