"""Runtime configuration for the Loopanel Research MCP server.

What: Centralizes server identity, Firestore scoping, and quote limits so every
module reads the same env-driven values.

How: Each setting is a module-level constant loaded once at import time via
``os.getenv``. Cursor/Claude pass overrides through ``.cursor/mcp.json`` ``env``.
"""

from __future__ import annotations

import os

# MCP server name shown to clients and used when registering tools.
SERVER_NAME = "loopanel-research"

# System prompt injected into the MCP session so the model cites evidence honestly.
SERVER_INSTRUCTIONS = (
    "Loopanel research MCP. "
    "Start with list_studies for named studies (not IDs alone). "
    "Use find_evidence for quotes; compare_options for A-vs-B decisions. "
    "Use themes_and_sentiment for theme clusters plus sentiment on a slice. "
    "If tools return no matches, say so honestly — never invent quotes. "
    "Counts: note_count (annotations) vs participant_count (distinct emails). "
    "Never invent '12 of 15 participants'. "
    "Citations include Looppanel clip links when LOOPANEL_APP_BASE_URL is set. "
    "For compare_options, cite evidence, separate notes vs participants, and flag "
    "uncertainty — there is no severity field in the schema."
)

# Base URL for shareable clip links in citation output (override per deployment).
LOOPANEL_APP_BASE_URL = os.getenv("LOOPANEL_APP_BASE_URL", "https://app.looppanel.com").rstrip(
    "/"
)

# Firestore collection name for annotation/quote documents.
ANNOTATIONS_TABLE = "annotations"

# Default workspace when tools omit workspace_id; set via LOOPANEL_WORKSPACE_ID env.
DEFAULT_WORKSPACE_ID = os.getenv("LOOPANEL_WORKSPACE_ID", "")

# Optional project filter applied when tools omit project_id; empty env → None.
DEFAULT_PROJECT_ID = os.getenv("LOOPANEL_PROJECT_ID", "").strip() or None

# GCP project id for the Firestore client; defaults to production staging project.
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "looppanel")

# Default cap on find_evidence results to keep MCP responses readable.
DEFAULT_QUOTE_LIMIT = 20
