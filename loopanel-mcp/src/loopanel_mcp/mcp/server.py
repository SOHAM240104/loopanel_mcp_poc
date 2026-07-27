from __future__ import annotations

from typing import Literal

from fastmcp import FastMCP
from fastmcp.tools.tool import ToolResult
from fastmcp.utilities.types import Image
from mcp.types import TextContent
from starlette.requests import Request
from starlette.responses import HTMLResponse, Response

from loopanel_mcp.config import SERVER_INSTRUCTIONS, SERVER_NAME, VIEWER_PATH_PREFIX
from loopanel_mcp.domain.models import Sentiment
from loopanel_mcp.formatting.citations import to_citation
from loopanel_mcp.formatting.markdown import (
    projects_markdown,
    quotes_markdown,
    transcript_detail_markdown,
)
from loopanel_mcp.mcp.prompts import (
    ABSENCE_CHECK,
    PRIORITIZE_DECISION,
    SENTIMENT_DEEP_DIVE,
    STAKEHOLDER_DECK,
)
from loopanel_mcp.services.artifacts import ArtifactService
from loopanel_mcp.services.charts import ChartService
from loopanel_mcp.services.markmap import MarkmapService
from loopanel_mcp.services.research import ResearchService
from loopanel_mcp.viewer import html_store

research = ResearchService()
charts = ChartService(research)
artifacts = ArtifactService(research, charts)
markmaps = MarkmapService(research)

mcp = FastMCP(SERVER_NAME, instructions=SERVER_INSTRUCTIONS)


@mcp.custom_route(f"{VIEWER_PATH_PREFIX}{{artifact_id}}", methods=["GET"])
async def view_markmap(request: Request) -> Response:
    """Short-lived Markmap HTML viewer (sse/http transports)."""
    artifact_id = request.path_params["artifact_id"]
    html = html_store.get(artifact_id)
    if html is None:
        return HTMLResponse(
            "<!DOCTYPE html><title>Expired</title>"
            "<p>This markmap expired or is unknown.</p>",
            status_code=404,
        )
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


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
    """List workspace summary: projects, counts, transcripts, sentiment, tags, themes."""
    research.ensure_ready()
    return research.workspace_summary().model_dump(mode="json")


@mcp.tool
def list_projects(workspace_id: str | None = None) -> str:
    """List named studies/projects with dates, session counts, summary highlights, and insights."""
    research.ensure_ready()
    return projects_markdown(research.list_projects(workspace_id))


@mcp.tool
def search_research(
    query: str,
    workspace_id: str | None = None,
    project_id: str | None = None,
    tag: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> str:
    """Search annotations by keyword/theme with optional project, tag, and date filters."""
    research.ensure_ready()
    rows = research.search(
        query,
        workspace_id,
        project_id=project_id,
        tag=tag,
        date_from=date_from,
        date_to=date_to,
    )
    citations = [to_citation(item) for item in rows]
    caution = research.evidence_counts(rows).caution if rows else None
    return quotes_markdown(
        citations,
        f'Search: “{query}”',
        evidence_caution=caution,
    )


@mcp.tool
def find_quotes(
    query: str | None = None,
    sentiment: Literal["positive", "negative", "neutral"] | None = None,
    transcript_id: str | None = None,
    project_id: str | None = None,
    tag: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 20,
) -> str:
    """Find evidence quotes with sentiment, project, tag, transcript, and date filters."""
    research.ensure_ready()
    parsed = Sentiment(sentiment) if sentiment else None
    rows = research.find_quotes(
        query=query,
        sentiment=parsed,
        transcript_id=transcript_id,
        project_id=project_id,
        tag=tag,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )
    citations = [to_citation(item) for item in rows]
    caution = research.evidence_counts(rows).caution if rows else None
    return quotes_markdown(citations, "Evidence quotes", evidence_caution=caution)


@mcp.tool
def get_transcript(transcript_id: str) -> str:
    """Return session summary plus annotations for a transcript, ordered by timestamp."""
    research.ensure_ready()
    detail = research.transcript_detail(transcript_id)
    if detail is None:
        return (
            f"## Transcript `{transcript_id}`\n\n"
            "No transcript or annotations found.\n"
        )
    return transcript_detail_markdown(detail)


@mcp.tool
def synthesize_themes(
    workspace_id: str | None = None,
    project_id: str | None = None,
    tag: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict:
    """Cluster annotations into research themes with summaries and citations."""
    research.ensure_ready()
    return research.themes_result(
        workspace_id,
        project_id=project_id,
        tag=tag,
        date_from=date_from,
        date_to=date_to,
    ).model_dump(mode="json")


@mcp.tool
def sentiment_breakdown(
    query: str | None = None,
    project_id: str | None = None,
    tag: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict:
    """Return positive / negative / neutral counts for the workspace or a filtered slice."""
    research.ensure_ready()
    return research.sentiment_breakdown(
        query,
        project_id=project_id,
        tag=tag,
        date_from=date_from,
        date_to=date_to,
    ).model_dump(mode="json")


@mcp.tool(output_schema=None)
def generate_chart(question: str, title: str | None = None) -> ToolResult:
    """Generate a question-aware PNG chart (inline image) plus markdown counts/tables."""
    research.ensure_ready()
    artifact = charts.generate(question, title)
    return _markdown_and_png(artifact.markdown, artifact.png)


@mcp.tool
def generate_markmap(
    title: str = "Loopanel Research Markmap",
    query: str | None = None,
) -> dict:
    """Interactive research Markmap. Returns short-lived http:// open_url — tell the user to click it (do not invent your own diagram)."""
    research.ensure_ready()
    artifact = markmaps.generate(title=title, query=query)
    return {
        "markdown": artifact.markdown,
        "outline": artifact.outline,
        "open_url": artifact.open_url,
        "tree": artifact.tree,
    }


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


@mcp.prompt
def absence_check(topic: str = "export problems") -> str:
    """Honest presence/absence check — never fabricate when tools return zero hits."""
    return ABSENCE_CHECK.format(topic=topic)


@mcp.prompt
def prioritize_decision(
    question: str = "Should we prioritize onboarding or search improvements?",
) -> str:
    """Research-backed prioritization with cites, note vs participant counts, and uncertainty."""
    return PRIORITIZE_DECISION.format(question=question)
