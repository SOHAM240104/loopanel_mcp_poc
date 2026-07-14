from __future__ import annotations

from typing import Literal

from fastmcp import FastMCP
from fastmcp.tools.tool import ToolResult
from fastmcp.utilities.types import Image
from mcp.types import TextContent

from loopanel_mcp.config import SERVER_INSTRUCTIONS, SERVER_NAME
from loopanel_mcp.domain.models import Sentiment
from loopanel_mcp.formatting.citations import to_citation
from loopanel_mcp.formatting.markdown import quotes_markdown
from loopanel_mcp.mcp.prompts import SENTIMENT_DEEP_DIVE, STAKEHOLDER_DECK
from loopanel_mcp.services.artifacts import ArtifactService
from loopanel_mcp.services.charts import ChartService
from loopanel_mcp.services.research import ResearchService

research = ResearchService()
charts = ChartService(research)
artifacts = ArtifactService(research, charts)

mcp = FastMCP(SERVER_NAME, instructions=SERVER_INSTRUCTIONS)


def _markdown_and_png(markdown: str, png: bytes) -> ToolResult:
    """Text + image without structured JSON (Cursor rejects Image in output schemas)."""
    return ToolResult(
        content=[
            TextContent(type="text", text=markdown),
            Image(data=png, format="png"),
        ]
    )


@mcp.tool
def list_workspace() -> dict:
    """List workspace summary: counts, transcripts, sentiment mix, and themes."""
    research.ensure_ready()
    return research.workspace_summary().model_dump(mode="json")


@mcp.tool
def search_research(query: str, workspace_id: str | None = None) -> str:
    """Search annotations by keyword or theme. Returns citation cards for inline chat."""
    research.ensure_ready()
    citations = [to_citation(item) for item in research.search(query, workspace_id)]
    return quotes_markdown(citations, f'Search: “{query}”')


@mcp.tool
def find_quotes(
    query: str | None = None,
    sentiment: Literal["positive", "negative", "neutral"] | None = None,
    transcript_id: str | None = None,
    limit: int = 20,
) -> str:
    """Find evidence quotes with optional sentiment and transcript filters."""
    research.ensure_ready()
    parsed = Sentiment(sentiment) if sentiment else None
    citations = [
        to_citation(item)
        for item in research.find_quotes(
            query=query,
            sentiment=parsed,
            transcript_id=transcript_id,
            limit=limit,
        )
    ]
    return quotes_markdown(citations, "Evidence quotes")


@mcp.tool
def get_transcript(transcript_id: str) -> str:
    """Return all annotations for a transcript, ordered by timestamp."""
    research.ensure_ready()
    citations = [to_citation(item) for item in research.transcript(transcript_id)]
    return quotes_markdown(citations, f"Transcript `{transcript_id}`")


@mcp.tool
def synthesize_themes(workspace_id: str | None = None) -> dict:
    """Cluster annotations into research themes with summaries and citations."""
    research.ensure_ready()
    return research.themes_result(workspace_id).model_dump(mode="json")


@mcp.tool
def sentiment_breakdown(query: str | None = None) -> dict:
    """Return positive / negative / neutral counts for the workspace or a search slice."""
    research.ensure_ready()
    return research.sentiment_breakdown(query).model_dump(mode="json")


@mcp.tool(output_schema=None)
def generate_chart(question: str, title: str | None = None) -> ToolResult:
    """Generate a question-aware PNG chart (inline image) plus markdown counts/tables."""
    research.ensure_ready()
    artifact = charts.generate(question, title)
    return _markdown_and_png(artifact.markdown, artifact.png)


@mcp.tool
def generate_mindmap(
    title: str = "Loopanel Research Mindmap",
    query: str | None = None,
) -> str:
    """Generate a Mermaid mindmap and theme cards for inline chat."""
    research.ensure_ready()
    return artifacts.mindmap(title=title, query=query)


@mcp.tool
def generate_presentation(
    title: str = "From interviews to decisions",
    subtitle: str = "Gamma-style research deck · insight cards · all inside chat",
    focus_query: str | None = None,
) -> str:
    """Generate a markdown stakeholder deck with insight cards for inline chat."""
    research.ensure_ready()
    return artifacts.presentation(
        title=title,
        subtitle=subtitle,
        focus_query=focus_query,
    )


@mcp.tool(output_schema=None)
def evidence_pack(focus_query: str | None = None) -> ToolResult:
    """One-shot PRD pack: themes, PNG chart, and top citations."""
    research.ensure_ready()
    markdown, png = artifacts.evidence_pack(focus_query)
    return _markdown_and_png(markdown, png)


@mcp.prompt
def stakeholder_deck(topic: str | None = None) -> str:
    """Build a full stakeholder research package in chat."""
    focus = f"Focus topic: {topic}" if topic else "Cover the full demo workspace."
    return STAKEHOLDER_DECK.format(focus=focus)


@mcp.prompt
def sentiment_deep_dive(
    sentiment: Literal["negative", "positive", "neutral"] = "negative",
) -> str:
    """Deep dive on a sentiment slice with quotes and a focused deck."""
    return SENTIMENT_DEEP_DIVE.format(sentiment=sentiment)
