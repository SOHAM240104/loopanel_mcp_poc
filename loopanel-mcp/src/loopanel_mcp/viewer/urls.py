from __future__ import annotations

import socket

from loopanel_mcp.config import (
    MCP_HTTP_PORT,
    MCP_TRANSPORT,
    VIEWER_PATH_PREFIX,
    VIEWER_PORT,
    VIEWER_PUBLIC_BASE,
)


def lan_ipv4() -> str | None:
    """Best-effort LAN address (may be wrong on multi-homed hosts)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return None


def viewer_base_url() -> str:
    """Public base for markmap viewer links (clickable http:// in chat clients)."""
    if VIEWER_PUBLIC_BASE:
        return VIEWER_PUBLIC_BASE.rstrip("/")

    if MCP_TRANSPORT in {"sse", "http", "streamable-http"}:
        host = lan_ipv4() or "127.0.0.1"
        return f"http://{host}:{MCP_HTTP_PORT}"

    return f"http://127.0.0.1:{VIEWER_PORT}"


def markmap_view_url(artifact_id: str) -> str:
    return f"{viewer_base_url()}{VIEWER_PATH_PREFIX}{artifact_id}"
