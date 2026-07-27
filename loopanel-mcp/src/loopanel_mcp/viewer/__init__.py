from __future__ import annotations

from loopanel_mcp.config import MCP_TRANSPORT, VIEWER_TTL_SECONDS
from loopanel_mcp.viewer.stdio_server import ensure_stdio_viewer
from loopanel_mcp.viewer.store import HtmlArtifactStore
from loopanel_mcp.viewer.urls import markmap_view_url

html_store = HtmlArtifactStore(ttl_seconds=VIEWER_TTL_SECONDS)


def publish_markmap_html(html: str) -> str:
    """Store HTML in memory and return a clickable short-lived http:// viewer URL."""
    artifact_id = html_store.put(html)
    if MCP_TRANSPORT not in {"sse", "http", "streamable-http"}:
        ensure_stdio_viewer(html_store)
    return markmap_view_url(artifact_id)
