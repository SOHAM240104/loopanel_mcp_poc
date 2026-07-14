from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SEED_PATH = PROJECT_ROOT / "data" / "seed_annotations.json"
DB_PATH = PROJECT_ROOT / "db" / "annotations.json"
EXPORTS_DIR = PROJECT_ROOT / "exports" / "charts"

ANNOTATIONS_TABLE = "annotations"
DEFAULT_WORKSPACE_ID = "hhkbdao9cUFkHgZxfdUf"

SERVER_NAME = "loopanel-research"
SERVER_INSTRUCTIONS = (
    "Loopanel research MCP. "
    "generate_chart returns a PNG image plus short markdown — show the image in chat. "
    "Mindmaps/decks are Mermaid/markdown for the chat reply."
)

DEFAULT_QUOTE_LIMIT = 20
MAX_TIMELINE_POINTS = 12
MAX_MINDMAP_QUOTES_PER_SENTIMENT = 3
MAX_DECK_QUOTES_PER_THEME = 3

# stdio (local) | sse (Claude Desktop LAN) | http
MCP_TRANSPORT = os.getenv("MCP_TRANSPORT", "stdio").strip().lower()
MCP_HTTP_HOST = os.getenv("MCP_HTTP_HOST", "0.0.0.0")
MCP_HTTP_PORT = int(os.getenv("MCP_HTTP_PORT", "8000"))
MCP_HTTP_PATH = os.getenv("MCP_HTTP_PATH", "/mcp")
MCP_SSE_PATH = os.getenv("MCP_SSE_PATH", "/sse")
