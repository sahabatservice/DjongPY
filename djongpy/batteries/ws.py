"""Native RFC 6455 WebSocket handshake and wire-frame codec with zero external dependencies."""

from __future__ import annotations

import base64
import hashlib
import os
import struct
from typing import Any

WS_MAGIC_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

OPCODE_CONTINUATION = 0x0
OPCODE_TEXT = 0x1
OPCODE_BINARY = 0x2
OPCODE_CLOSE = 0x8
OPCODE_PING = 0x9
OPCODE_PONG = 0xA


def compute_accept_key(sec_websocket_key: str) -> str:
    """Computes the RFC 6455 `Sec-WebSocket-Accept` header value from `Sec-WebSocket-Key`."""
    if not sec_websocket_key or not sec_websocket_key.strip():
        raise ValueError("sec_websocket_key must be a non-empty string")
    raw = (sec_websocket_key.strip() + WS_MAGIC_GUID).encode("ascii")
    digest = hashlib.sha1(raw).digest()
    return base64.b64encode(digest).decode("ascii")


def _apply_mask(payload: bytes, mask_key: bytes) -> bytes:
    """XORs `payload` with a 4-byte RFC 6455 masking key."""
    return bytes(b ^ mask_key[i & 3] for i, b in enumerate(payload))


def encode_frame(
    payload: str | bytes = b"",
    opcode: int = OPCODE_TEXT,
    *,
    fin: bool = True,
    mask: bool = False,
    mask_key: bytes | None = None,
) -> bytes:
    """Encodes a payload and opcode into an RFC 6455 WebSocket wire frame."""
    if isinstance(payload, str):
        body = payload.encode("utf-8")
    elif isinstance(payload, (bytes, bytearray)):
        body = bytes(payload)
    else:
        raise TypeError("payload must be str or bytes")

    if not (0 <= opcode <= 0xF):
        raise ValueError("opcode must be between 0x0 and 0xF")

    first_byte = (0x80 if fin else 0x00) | (opcode & 0x0F)
    length = len(body)
    mask_bit = 0x80 if mask else 0x00

    header = bytearray([first_byte])
    if length < 126:
        header.append(mask_bit | length)
    elif length <= 0xFFFF:
        header.append(mask_bit | 126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(mask_bit | 127)
        header.extend(struct.pack("!Q", length))

    if mask:
        key = os.urandom(4) if mask_key is None else bytes(mask_key)
        if len(key) != 4:
            raise ValueError("mask_key must be exactly 4 bytes")
        header.extend(key)
        body = _apply_mask(body, key)

    return bytes(header) + body


def decode_frame(data: bytes | bytearray) -> dict[str, Any]:
    """Decodes a single RFC 6455 WebSocket wire frame (masked or unmasked)."""
    buf = bytes(data)
    if len(buf) < 2:
        raise ValueError("Incomplete WebSocket frame: header requires at least 2 bytes")

    b0 = buf[0]
    b1 = buf[1]
    fin = bool(b0 & 0x80)
    opcode = b0 & 0x0F
    masked = bool(b1 & 0x80)
    length = b1 & 0x7F
    offset = 2

    if length == 126:
        if len(buf) < offset + 2:
            raise ValueError("Incomplete WebSocket frame: missing 16-bit payload length")
        (length,) = struct.unpack("!H", buf[offset : offset + 2])
        offset += 2
    elif length == 127:
        if len(buf) < offset + 8:
            raise ValueError("Incomplete WebSocket frame: missing 64-bit payload length")
        (length,) = struct.unpack("!Q", buf[offset : offset + 8])
        offset += 8

    mask_key: bytes | None = None
    if masked:
        if len(buf) < offset + 4:
            raise ValueError("Incomplete WebSocket frame: missing 4-byte mask key")
        mask_key = buf[offset : offset + 4]
        offset += 4

    end = offset + length
    if len(buf) < end:
        raise ValueError(f"Incomplete WebSocket frame: expected {length} payload bytes, got {len(buf) - offset}")

    payload = buf[offset:end]
    if masked and mask_key is not None:
        payload = _apply_mask(payload, mask_key)

    text: str | None = None
    close_code: int | None = None
    close_reason = ""

    if opcode == OPCODE_TEXT:
        text = payload.decode("utf-8")
    elif opcode == OPCODE_CLOSE and len(payload) >= 2:
        (close_code,) = struct.unpack("!H", payload[:2])
        close_reason = payload[2:].decode("utf-8", errors="replace")

    return {
        "fin": fin,
        "opcode": opcode,
        "masked": masked,
        "payload": payload,
        "text": text,
        "close_code": close_code,
        "close_reason": close_reason,
        "frame_length": end,
    }


def build_pong_frame(payload: bytes = b"") -> bytes:
    """Builds an unmasked RFC 6455 PONG control frame echoing `payload`."""
    return encode_frame(payload, opcode=OPCODE_PONG)


def build_close_frame(code: int = 1000, reason: str = "") -> bytes:
    """Builds an unmasked RFC 6455 CLOSE control frame with status code and optional reason."""
    body = struct.pack("!H", code) + reason.encode("utf-8")
    return encode_frame(body, opcode=OPCODE_CLOSE)
