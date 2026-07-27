from __future__ import annotations

import sys

from loopanel_mcp.config import (
    MCP_HTTP_HOST,
    MCP_HTTP_PATH,
    MCP_HTTP_PORT,
    MCP_SSE_PATH,
    MCP_TRANSPORT,
    VIEWER_PATH_PREFIX,
    VIEWER_PORT,
    VIEWER_TTL_SECONDS,
)
from loopanel_mcp.mcp.server import mcp
from loopanel_mcp.repository import get_repository
from loopanel_mcp.viewer.urls import lan_ipv4


def _log(message: str) -> None:
    """Diagnostics must not use stdout — stdio MCP reserves it for JSON-RPC."""
    print(message, file=sys.stderr, flush=True)


def _allowed_hosts(lan: str | None) -> list[str]:
    # Claude Desktop / remote clients often send Host with :port; allow broadly for LAN demos.
    allowed = ["*", "localhost", "127.0.0.1"]
    if lan:
        allowed.extend([lan, f"{lan}:{MCP_HTTP_PORT}"])
    return allowed


def _run_network(transport: str, path: str, label: str) -> None:
    lan = lan_ipv4()
    _log(
        f"Loopanel MCP ({label}) listening on "
        f"http://{MCP_HTTP_HOST}:{MCP_HTTP_PORT}{path}"
    )
    if lan:
        _log(
            f"Teammates on the same Wi-Fi can use: "
            f"http://{lan}:{MCP_HTTP_PORT}{path}"
        )
    _log(
        f"Markmap viewer: http://{lan or '127.0.0.1'}:{MCP_HTTP_PORT}"
        f"{VIEWER_PATH_PREFIX}<id> "
        f"(TTL {VIEWER_TTL_SECONDS}s)"
    )
    _log("Press Ctrl+C to stop.")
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

    # Never print to stdout here — Cursor/Claude parse stdout as JSON-RPC only.
    _log(
        f"Markmap viewer (stdio): http://127.0.0.1:{VIEWER_PORT}"
        f"{VIEWER_PATH_PREFIX}<id> "
        f"(starts on first generate_markmap, TTL {VIEWER_TTL_SECONDS}s)"
    )
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
