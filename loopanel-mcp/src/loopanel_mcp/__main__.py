"""CLI entrypoint: start the Loopanel Research MCP server over stdio.

What: ``python -m loopanel_mcp`` boots the server for Cursor and Claude Desktop.

How: Logs Firestore project context to stderr, then runs FastMCP on stdio transport.
Firestore connects lazily on the first tool call.
"""

from __future__ import annotations

import sys

from loopanel_mcp.config import GCP_PROJECT_ID
from loopanel_mcp.mcp_server import mcp


def _log(message: str) -> None:
    """Write a startup/status line to stderr (stdio transport uses stdout for MCP)."""
    print(message, file=sys.stderr, flush=True)


def main() -> None:
    """Start MCP; Firestore connects lazily on the first tool call."""
    _log(f"Firestore project={GCP_PROJECT_ID}")
    _log(
        "Firestore uses Application Default Credentials. "
        "If tools fail, run: gcloud auth application-default login --no-launch-browser"
    )
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
