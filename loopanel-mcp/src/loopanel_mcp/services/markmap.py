from __future__ import annotations

import html as html_lib
import re
from dataclasses import dataclass

from loopanel_mcp.config import MAX_MARKMAP_QUOTES_PER_SENTIMENT, VIEWER_TTL_SECONDS
from loopanel_mcp.domain.models import Sentiment, ThemeCluster
from loopanel_mcp.formatting.markdown import clip
from loopanel_mcp.services.research import ResearchService
from loopanel_mcp.viewer import publish_markmap_html

_CDN = "https://cdn.jsdelivr.net/npm/markmap-autoloader@0.18"


@dataclass(frozen=True)
class MarkmapArtifact:
    """On-the-fly Markmap with a short-lived http:// viewer link (no disk write)."""

    markdown: str
    outline: str
    open_url: str
    tree: dict


class MarkmapService:
    """Build research Markmaps (Markdown outline → TTL http viewer)."""

    def __init__(self, research: ResearchService | None = None) -> None:
        self._research = research or ResearchService()

    def generate(
        self,
        title: str = "Loopanel Research Markmap",
        query: str | None = None,
    ) -> MarkmapArtifact:
        themes = self._resolve_themes(query)
        outline = self._outline_markdown(title, themes)
        tree = outline_to_tree(outline)
        html = render_markmap_html(title, outline)
        open_url = publish_markmap_html(html)
        reply = self._reply_markdown(title, query, outline, open_url, themes)
        return MarkmapArtifact(
            markdown=reply,
            outline=outline,
            open_url=open_url,
            tree=tree,
        )

    def _resolve_themes(self, query: str | None) -> list[ThemeCluster]:
        themes = self._research.synthesize_themes()
        if not query:
            return themes
        hits = {annotation.id for annotation in self._research.search(query)}
        filtered = self._research.filter_themes_by_ids(themes, hits)
        return filtered or themes

    def _outline_markdown(self, title: str, themes: list[ThemeCluster]) -> str:
        lines = [f"# {title}", ""]
        for theme in themes:
            lines.append(f"## {theme.title}")
            lines.append(f"- Lean: {theme.sentiment.value}")
            lines.append(f"- Quotes: {len(theme.quotes)}")
            for sentiment in (
                Sentiment.NEGATIVE,
                Sentiment.POSITIVE,
                Sentiment.NEUTRAL,
            ):
                quotes = [q for q in theme.quotes if q.data is sentiment]
                if not quotes:
                    continue
                lines.append(f"### {sentiment.value} ({len(quotes)})")
                for quote in quotes[:MAX_MARKMAP_QUOTES_PER_SENTIMENT]:
                    lines.append(f"- {clip(quote.text, 72)}")
            lines.append("")
        return "\n".join(lines).rstrip() + "\n"

    def _reply_markdown(
        self,
        title: str,
        query: str | None,
        outline: str,
        open_url: str,
        themes: list[ThemeCluster],
    ) -> str:
        focus = f"Focus: “{query}”" if query else "Focus: full workspace"
        theme_lines = [
            f"- **{theme.title}** ({theme.sentiment.value}, {len(theme.quotes)} quotes)"
            for theme in themes
        ]
        ttl_mins = max(1, VIEWER_TTL_SECONDS // 60)
        return (
            f"## {title}\n\n"
            f"_{focus}_ · short-lived viewer (~{ttl_mins} min, not saved to disk)\n\n"
            f"**Open interactive map:** [Click to open]({open_url})\n\n"
            f"### Themes\n\n"
            + "\n".join(theme_lines)
            + "\n\n### Markmap outline\n\n"
            f"```markdown\n{outline.rstrip()}\n```\n"
        )


def render_markmap_html(title: str, outline: str) -> str:
    safe_title = html_lib.escape(title)
    safe_outline = html_lib.escape(outline)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{safe_title}</title>
  <style>
    html, body {{ margin: 0; height: 100%; background: #f7f5f1; }}
    .markmap {{
      position: relative;
      width: 100%;
      height: 100vh;
    }}
    .markmap > svg {{
      width: 100%;
      height: 100%;
    }}
  </style>
</head>
<body>
  <pre class="markmap">{safe_outline}</pre>
  <script src="{_CDN}"></script>
</body>
</html>
"""


def outline_to_tree(outline: str) -> dict:
    """Parse `#` / `##` / `###` / `-` Markdown into a Markmap-shaped tree."""
    root: dict = {"content": "root", "children": []}
    stack: list[tuple[int, dict]] = [(0, root)]

    for raw in outline.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        heading = re.match(r"^(#{1,6})\s+(.+)$", line)
        if heading:
            depth = len(heading.group(1))
            node = {"content": heading.group(2).strip(), "children": []}
            while stack and stack[-1][0] >= depth:
                stack.pop()
            stack[-1][1].setdefault("children", []).append(node)
            stack.append((depth, node))
            continue
        bullet = re.match(r"^-\s+(.+)$", line)
        if bullet and stack:
            leaf = {"content": bullet.group(1).strip(), "children": []}
            stack[-1][1].setdefault("children", []).append(leaf)

    if root["children"]:
        return root["children"][0]
    return root
