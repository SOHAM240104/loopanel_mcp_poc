from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

WORKSPACE_SEED_PATH = PROJECT_ROOT / "data" / "seed_workspace.json"
DB_PATH = PROJECT_ROOT / "db" / "workspace.json"

ANNOTATIONS_TABLE = "annotations"
DEFAULT_WORKSPACE_ID = "hhkbdao9cUFkHgZxfdUf"

SERVER_NAME = "loopanel-research"
SERVER_INSTRUCTIONS = (
    "Loopanel research MCP. "
    "When the user asks for a markmap / interactive theme map of research "
    "(e.g. 'markmap on bias'), always call generate_markmap — do not invent a "
    "generic taxonomy or draw your own diagram. "
    "Use list_projects for named studies (not IDs alone). "
    "If search/find_quotes returns no matches, say so honestly — never invent quotes. "
    "Counts: tools report note_count (annotations) and participant_count "
    "(distinct annotation.email when present). Never invent '12 of 15 participants'. "
    "For prioritization, cite evidence, separate notes vs participants, and flag "
    "uncertainty — there is no severity field in the schema. "
    "Artifacts are on-the-fly (HTML is not persisted to disk). "
    "generate_chart returns an inline PNG plus an open_url data link. "
    "generate_markmap returns a short-lived http:// open_url viewer — tell the "
    "user to click that link (do not rebuild the map). "
    "Decks are markdown for the chat reply."
)

DEFAULT_QUOTE_LIMIT = 20
MAX_TIMELINE_POINTS = 12
MAX_MARKMAP_QUOTES_PER_SENTIMENT = 3
MAX_DECK_QUOTES_PER_THEME = 3

MCP_TRANSPORT = os.getenv("MCP_TRANSPORT", "stdio").strip().lower()
MCP_HTTP_HOST = os.getenv("MCP_HTTP_HOST", "0.0.0.0")
MCP_HTTP_PORT = int(os.getenv("MCP_HTTP_PORT", "8000"))
MCP_HTTP_PATH = os.getenv("MCP_HTTP_PATH", "/mcp")
MCP_SSE_PATH = os.getenv("MCP_SSE_PATH", "/sse")

VIEWER_HOST = os.getenv("VIEWER_HOST", "127.0.0.1").strip()
VIEWER_PORT = int(os.getenv("VIEWER_PORT", "8765"))
VIEWER_TTL_SECONDS = int(os.getenv("VIEWER_TTL_SECONDS", "3600"))
VIEWER_PUBLIC_BASE = os.getenv("VIEWER_PUBLIC_BASE", "").strip() or None
VIEWER_PATH_PREFIX = "/view/markmap/"
