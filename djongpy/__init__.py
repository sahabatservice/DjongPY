"""DjongPY — Zero-dependency, batteries-included full-stack reactive Python framework."""

from djongpy.batteries.ai import DjongAI
from djongpy.batteries.auth import DjongAuth
from djongpy.batteries.cache import DjongCache
from djongpy.batteries.db import DjongDB
from djongpy.batteries.db_adapters import connect_database, register_db_driver
from djongpy.batteries.extras import (
    DjongEvents,
    create_rbac,
    generate_totp,
    load_env,
    to_csv,
    to_ndjson,
    verify_totp,
)
from djongpy.batteries.i18n import DjongI18n
from djongpy.batteries.jobs import DjongJobs
from djongpy.batteries.live import LiveHub, format_sse
from djongpy.batteries.resilience import CircuitBreaker, CircuitBreakerOpenError
from djongpy.batteries.security import (
    cors,
    csrf_protection,
    is_safe_external_url,
    logger,
    rate_limit,
    redact_secrets,
    secure_headers,
)
from djongpy.batteries.sqlite import DjongSQLite
from djongpy.batteries.static import serve_static
from djongpy.batteries.telemetry import create_telemetry, metrics_plugin
from djongpy.batteries.webhooks import DjongWebhooks
from djongpy.batteries.ws import (
    OPCODE_BINARY,
    OPCODE_CLOSE,
    OPCODE_CONTINUATION,
    OPCODE_PING,
    OPCODE_PONG,
    OPCODE_TEXT,
    WS_MAGIC_GUID,
    build_close_frame,
    build_pong_frame,
    compute_accept_key,
    decode_frame,
    encode_frame,
)
from djongpy.core.app import Context, DjongApp, create_app
from djongpy.core.schema import SchemaError, s
from djongpy.core.testing import TestClient, create_test_client
from djongpy.plugins.defaults import cors_plugin, logger_plugin, rate_limit_plugin, security_plugin
from djongpy.ui.ssr import escape_html, raw, render_page

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "Context",
    "DjongApp",
    "create_app",
    "s",
    "SchemaError",
    "TestClient",
    "create_test_client",
    "DjongDB",
    "DjongSQLite",
    "connect_database",
    "register_db_driver",
    "DjongAuth",
    "DjongJobs",
    "DjongCache",
    "DjongI18n",
    "DjongAI",
    "DjongWebhooks",
    "DjongEvents",
    "LiveHub",
    "format_sse",
    "WS_MAGIC_GUID",
    "OPCODE_CONTINUATION",
    "OPCODE_TEXT",
    "OPCODE_BINARY",
    "OPCODE_CLOSE",
    "OPCODE_PING",
    "OPCODE_PONG",
    "compute_accept_key",
    "encode_frame",
    "decode_frame",
    "build_pong_frame",
    "build_close_frame",
    "create_telemetry",
    "metrics_plugin",
    "CircuitBreaker",
    "CircuitBreakerOpenError",
    "create_rbac",
    "to_csv",
    "to_ndjson",
    "generate_totp",
    "verify_totp",
    "load_env",
    "is_safe_external_url",
    "redact_secrets",
    "secure_headers",
    "csrf_protection",
    "rate_limit",
    "cors",
    "logger",
    "serve_static",
    "security_plugin",
    "rate_limit_plugin",
    "cors_plugin",
    "logger_plugin",
    "escape_html",
    "raw",
    "render_page",
]
