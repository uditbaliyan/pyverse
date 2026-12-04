"""Server-side twin of ``static/js/playground-hash.js``.

The shareable state is ``#code=<tag>.<body>`` and nothing else. ``z`` is
raw-deflate (what ``CompressionStream("deflate-raw")`` produces) and ``b`` is
plain UTF-8; the body is unpadded base64url. Server-rendered "Open in
Playground" links use this so the URL is already in the static HTML.
"""

from __future__ import annotations

import base64
import zlib

# Longer than this and the link is not offered (browsers and chat apps truncate).
MAX_ENCODED_CHARS = 6000


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def encode(code: str) -> str:
    """``<tag>.<body>`` for ``code``; the shorter of plain and compressed."""
    raw = code.encode("utf-8")
    packer = zlib.compressobj(9, zlib.DEFLATED, -15)
    packed = packer.compress(raw) + packer.flush()
    plain, small = "b." + _b64(raw), "z." + _b64(packed)
    return small if len(small) < len(plain) else plain


def decode(value: str) -> str:
    tag, _, body = value.partition(".")
    raw = _unb64(body)
    if tag == "z":
        return zlib.decompress(raw, -15).decode("utf-8")
    if tag == "b":
        return raw.decode("utf-8")
    msg = f"unknown tag {tag!r}"
    raise ValueError(msg)


def fragment(code: str) -> str:
    """``code=<tag>.<body>``, or ``""`` when empty or too long to share."""
    if not code or not code.strip():
        return ""
    encoded = encode(code)
    return f"code={encoded}" if len(encoded) <= MAX_ENCODED_CHARS else ""
