# Loopanel Research MCP

FastMCP + TinyDB demo of Looppanel-shaped annotations.
Charts are **matplotlib PNGs** returned as MCP images (works well in Claude).
Decks are markdown in chat.
Markmaps get a **short-lived http:// viewer URL** (clickable in chat; HTML stays in memory with TTL).

## Setup

```bash
cd loopanel-mcp
uv sync --extra dev
uv run pytest
```

## Cursor / Claude (stdio)

```json
{
  "mcpServers": {
    "loopanel-research": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "/ABS/PATH/to/loopanel-mcp",
        "python",
        "-m",
        "loopanel_mcp"
      ]
    }
  }
}
```

On first `generate_markmap`, a local viewer starts at `http://127.0.0.1:8765/view/markmap/<id>` (TTL 1h by default).

## LAN (Claude Desktop)

```bash
MCP_TRANSPORT=sse uv run python -m loopanel_mcp
# → http://<lan-ip>:8000/sse
# Markmaps: http://<lan-ip>:8000/view/markmap/<id>
```

Optional env:

| Variable | Default | Purpose |
|----------|---------|---------|
| `VIEWER_PORT` | `8765` | stdio-only viewer port |
| `VIEWER_HOST` | `127.0.0.1` | stdio viewer bind |
| `VIEWER_TTL_SECONDS` | `3600` | how long markmap links work |
| `VIEWER_PUBLIC_BASE` | _(auto)_ | override public base, e.g. `http://192.168.1.10:8000` |

## Tools

| Tool | Purpose |
|------|---------|
| `list_workspace`, `list_projects` | Workspace + named studies with summaries |
| `search_research`, `find_quotes`, `get_transcript` | Research (filters: project, tag, dates) |
| `synthesize_themes`, `sentiment_breakdown` | Analysis (same filters) |
| `generate_chart` | On-the-fly PNG in chat + `open_url` data link |
| `generate_markmap` | Research Markmap — clickable `http://` `open_url` (TTL viewer) |
| `generate_presentation`, `evidence_pack` | Artifacts |

Local DB: `db/workspace.json` seeded from `data/seed_workspace.json`.


## Example prompts

- List studies (names + summaries)
- Search onboarding friction and cite quotes
- Did anyone mention export problems? (absence)
- How's overall sentiment? (chart — notes vs participants)
- Should we prioritize onboarding or search? (use prioritize_decision prompt)
- Generate a markmap focused on bias
