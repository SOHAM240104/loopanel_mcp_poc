from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

from loopanel_mcp.config import VIEWER_HOST, VIEWER_PATH_PREFIX, VIEWER_PORT
from loopanel_mcp.viewer.store import HtmlArtifactStore

_server: ThreadingHTTPServer | None = None
_lock = threading.Lock()


def _handler_for(store: HtmlArtifactStore) -> type[BaseHTTPRequestHandler]:
    class MarkmapViewerHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A003
            return

        def do_GET(self) -> None:  # noqa: N802
            path = unquote(self.path.split("?", 1)[0])
            prefix = VIEWER_PATH_PREFIX
            if not path.startswith(prefix):
                self.send_error(404, "Not found")
                return
            artifact_id = path[len(prefix) :].strip("/")
            if not artifact_id or "/" in artifact_id:
                self.send_error(404, "Not found")
                return
            html = store.get(artifact_id)
            if html is None:
                self.send_error(404, "Expired or unknown markmap")
                return
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

    return MarkmapViewerHandler


def ensure_stdio_viewer(store: HtmlArtifactStore) -> None:
    """Background HTTP server for Cursor/stdio (FastMCP has no HTTP listener)."""
    global _server
    with _lock:
        if _server is not None:
            return
        handler = _handler_for(store)
        server = ThreadingHTTPServer((VIEWER_HOST, VIEWER_PORT), handler)
        thread = threading.Thread(
            target=server.serve_forever,
            name="loopanel-markmap-viewer",
            daemon=True,
        )
        thread.start()
        _server = server
