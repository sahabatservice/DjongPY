"""Prometheus-compatible HTTP telemetry middleware and metrics plugin with zero external dependencies."""

from __future__ import annotations

import threading
import time
from typing import Any, Callable


def _escape_label_value(value: str) -> str:
    """Escapes a Prometheus label value per the text exposition format specification."""
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


def create_telemetry(*, ignore_paths: set[str] | None = None) -> dict[str, Any]:
    """Creates a thread-safe HTTP telemetry collector returning middleware and Prometheus renderer."""
    ignored = set(ignore_paths) if ignore_paths is not None else {"/__djong/metrics"}
    lock = threading.Lock()
    state: dict[str, Any] = {
        "requests_total": 0,
        "errors_total": 0,
        "duration_ms_sum": 0.0,
        "routes": {},
    }

    async def middleware(ctx: Any, next_fn: Callable[[], Any]) -> None:
        """Records request count, error count, and elapsed duration for non-ignored paths."""
        if ctx.path in ignored:
            await next_fn()
            return

        started = time.perf_counter()
        errored = False
        try:
            await next_fn()
        except Exception:
            errored = True
            raise
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            status = 500 if errored else int(getattr(ctx, "status", 200))
            is_error = errored or status >= 400
            route_key = (str(ctx.method), str(ctx.path), str(status))
            with lock:
                state["requests_total"] += 1
                if is_error:
                    state["errors_total"] += 1
                state["duration_ms_sum"] += elapsed_ms
                state["routes"][route_key] = state["routes"].get(route_key, 0) + 1

    def render_prometheus() -> str:
        """Renders collected metrics in Prometheus text/plain exposition format (v0.0.4)."""
        with lock:
            req_total = state["requests_total"]
            err_total = state["errors_total"]
            dur_sum = state["duration_ms_sum"]
            routes = sorted(state["routes"].items())

        lines = [
            "# HELP djong_http_requests_total Total number of HTTP requests handled.",
            "# TYPE djong_http_requests_total counter",
            f"djong_http_requests_total {req_total}",
            "# HELP djong_http_errors_total Total number of HTTP error responses (4xx/5xx) or unhandled exceptions.",
            "# TYPE djong_http_errors_total counter",
            f"djong_http_errors_total {err_total}",
            "# HELP djong_http_duration_ms_sum Cumulative HTTP request duration in milliseconds.",
            "# TYPE djong_http_duration_ms_sum counter",
            f"djong_http_duration_ms_sum {dur_sum:.3f}",
        ]
        if routes:
            lines.append("# HELP djong_http_route_requests_total Total HTTP requests by method, path, and status.")
            lines.append("# TYPE djong_http_route_requests_total counter")
            for (method, path, status), count in routes:
                m = _escape_label_value(method)
                p = _escape_label_value(path)
                st = _escape_label_value(status)
                lines.append(f'djong_http_route_requests_total{{method="{m}",path="{p}",status="{st}"}} {count}')

        return "\n".join(lines) + "\n"

    def snapshot() -> dict[str, Any]:
        """Returns a structured copy of current telemetry counters."""
        with lock:
            return {
                "requests_total": state["requests_total"],
                "errors_total": state["errors_total"],
                "duration_ms_sum": round(state["duration_ms_sum"], 3),
                "routes": {f"{m} {p} [{st}]": cnt for (m, p, st), cnt in state["routes"].items()},
            }

    def reset() -> None:
        """Resets all telemetry counters to zero."""
        with lock:
            state["requests_total"] = 0
            state["errors_total"] = 0
            state["duration_ms_sum"] = 0.0
            state["routes"].clear()

    return {
        "middleware": middleware,
        "render_prometheus": render_prometheus,
        "snapshot": snapshot,
        "reset": reset,
    }


def metrics_plugin(path: str = "/__djong/metrics") -> dict[str, Any]:
    """DjongPY plugin that installs HTTP telemetry middleware and exposes a Prometheus endpoint."""

    def setup(app: Any) -> Callable[[Any], None]:
        """Installs the telemetry collector and middleware on `app` and returns a teardown callback."""
        telemetry = create_telemetry(ignore_paths={path})
        app._telemetry = telemetry
        app._telemetry_path = path
        app.use(telemetry["middleware"], plugin_name="djong:metrics")

        def teardown(a: Any) -> None:
            """Detaches the telemetry collector from `a` during plugin teardown."""
            if getattr(a, "_telemetry", None) is telemetry:
                a._telemetry = None

        return teardown

    return {
        "name": "djong:metrics",
        "version": "0.1.0",
        "setup": setup,
    }
