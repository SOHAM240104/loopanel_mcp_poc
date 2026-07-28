# Loopanel Research MCP

FastMCP research tools over Looppanel Firestore (staging / production).

## Setup

```bash
cd loopanel-mcp
uv sync
```

## Firestore auth

Authenticate once:

```bash
gcloud auth application-default login --no-launch-browser
gcloud config set project looppanel
```

## Environment

| Variable | Default | Purpose |
|----------|---------|---------|
| `GCP_PROJECT_ID` | `looppanel` | GCP project |
| `LOOPANEL_WORKSPACE_ID` | `hhkbdao9cUFkHgZxfdUf` | Scope queries to one workspace |
| `LOOPANEL_PROJECT_ID` | _(none)_ | Optional default project filter |

Smoke test:

```bash
export GCP_PROJECT_ID=looppanel
export LOOPANEL_WORKSPACE_ID=hhkbdao9cUFkHgZxfdUf
uv run python -c "from loopanel_mcp.firestore_repository import get_repository; r=get_repository(); r.ensure_ready(); print(len(r.list_projects()), 'projects')"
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
      ],
      "env": {
        "GCP_PROJECT_ID": "looppanel",
        "LOOPANEL_WORKSPACE_ID": "hhkbdao9cUFkHgZxfdUf"
      }
    }
  }
}
```

Refresh MCP in Cursor after editing.

## Layout

```
loopanel-mcp/
└── src/loopanel_mcp/
    ├── mcp_server.py
    ├── service.py
    ├── search.py
    ├── firestore_repository.py
    ├── models.py
    ├── formatters.py
    ├── config.py
    └── __main__.py
```

## Tools

| Tool | Purpose |
|------|---------|
| `list_studies`, `list_workspace` | Orientation — named studies and workspace stats |
| `find_evidence`, `get_transcript` | Evidence quotes with clip links |
| `themes_and_sentiment`, `compare_options` | Theme clusters, sentiment, and A-vs-B ranking |

| Variable | Default | Purpose |
|----------|---------|---------|
| `LOOPANEL_APP_BASE_URL` | `https://app.looppanel.com` | Clip links in citation output |

## Prompt

| Prompt | Purpose |
|--------|---------|
| `research_decision_guide` | Playbook for evidence-backed answers (explore, compare, or session deep-dive) |
