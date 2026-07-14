# Loopanel Research MCP

FastMCP + TinyDB demo of Looppanel-shaped annotations.
Charts are **matplotlib PNGs** returned as MCP images (works well in Claude).
Mindmaps/decks are Mermaid/markdown.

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

## LAN (Claude Desktop)

```bash
MCP_TRANSPORT=sse uv run python -m loopanel_mcp
# → http://<lan-ip>:8000/sse
```

## Tools

| Tool | Purpose |
|------|---------|
| `list_workspace`, `search_research`, `find_quotes`, `get_transcript` | Research |
| `synthesize_themes`, `sentiment_breakdown` | Analysis |
| `generate_chart` | Question → PNG + counts |
| `generate_mindmap`, `generate_presentation`, `evidence_pack` | Artifacts |

## Example prompts

- How's overall sentiment? (chart)
- Biggest themes
- Search peer feedback bias and cite quotes
- Generate a mindmap
