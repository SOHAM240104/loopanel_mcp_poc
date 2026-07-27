from __future__ import annotations

import base64


def data_url(mime: str, payload: bytes | str, *, encoding: str = "utf-8") -> str:
    """Build an openable data: URL (nothing written to disk)."""
    if isinstance(payload, str):
        raw = payload.encode(encoding)
    else:
        raw = payload
    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
