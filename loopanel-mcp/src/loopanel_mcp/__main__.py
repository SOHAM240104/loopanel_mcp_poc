from __future__ import annotations

import socket

from loopanel_mcp.config import (
    MCP_HTTP_HOST,
    MCP_HTTP_PATH,
    MCP_HTTP_PORT,
    MCP_SSE_PATH,
    MCP_TRANSPORT,
)
from loopanel_mcp.mcp.server import mcp
from loopanel_mcp.repository import get_repository


def _lan_ipv4() -> str | None:
    """Best-effort LAN address for demo instructions (may be wrong on multi-homed hosts)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return None


def _allowed_hosts(lan: str | None) -> list[str]:
    # Claude Desktop / remote clients often send Host with :port; allow broadly for LAN demos.
    allowed = ["*", "localhost", "127.0.0.1"]
    if lan:
        allowed.extend([lan, f"{lan}:{MCP_HTTP_PORT}"])
    return allowed


def _run_network(transport: str, path: str, label: str) -> None:
    lan = _lan_ipv4()
    print(
        f"Loopanel MCP ({label}) listening on "
        f"http://{MCP_HTTP_HOST}:{MCP_HTTP_PORT}{path}",
        flush=True,
    )
    if lan:
        print(
            f"Teammates on the same Wi-Fi can use: "
            f"http://{lan}:{MCP_HTTP_PORT}{path}",
            flush=True,
        )
    print("Press Ctrl+C to stop.", flush=True)
    mcp.run(
        transport=transport,
        host=MCP_HTTP_HOST,
        port=MCP_HTTP_PORT,
        path=path,
        allowed_hosts=_allowed_hosts(lan),
    )


def main() -> None:
    get_repository().ensure_ready()

    if MCP_TRANSPORT in {"sse"}:
        # Claude Desktop remote URL MCP expects SSE (text/event-stream).
        _run_network("sse", MCP_SSE_PATH, "SSE")
        return

    if MCP_TRANSPORT in {"http", "streamable-http"}:
        _run_network("http", MCP_HTTP_PATH, "HTTP")
        return

    if MCP_TRANSPORT != "stdio":
        raise SystemExit(
            f"Unsupported MCP_TRANSPORT={MCP_TRANSPORT!r}. "
            "Use 'stdio', 'sse' (Claude Desktop LAN), or 'http'."
        )

    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
