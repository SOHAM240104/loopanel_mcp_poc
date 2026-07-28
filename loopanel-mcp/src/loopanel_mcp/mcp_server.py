"""MCP server: registers research tools and prompts on top of ResearchService.

What: Exposes Looppanel research capabilities (search, quotes, themes, sentiment,
option comparison) as MCP tools Cursor/Claude can call during chat.

How: FastMCP decorators bind thin handlers that warm the repo, delegate to
``ResearchService``, and format results as polished markdown strings.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal, TypeVar

from fastmcp import FastMCP

from loopanel_mcp.config import SERVER_INSTRUCTIONS, SERVER_NAME
from loopanel_mcp.formatters import (
    compare_options_markdown,
    quotes_markdown,
    sentiment_markdown,
    studies_markdown,
    themes_markdown,
    to_citation,
    transcript_detail_markdown,
    workspace_markdown,
)
from loopanel_mcp.models import Sentiment
from loopanel_mcp.service import ResearchService

RESEARCH_DECISION_GUIDE = """\
You are answering a research-backed product question using Looppanel MCP tools only.

## Question
{question_block}

## Scope (if provided)
{scope_block}

## Workflow — pick what fits the question

**Orient first** when you do not know the workspace or study names:
- `list_workspace` — counts, sentiment, tags
- `list_studies` — named studies with highlights (prefer names over raw IDs)

**Single topic or area** ("what do users say about X?", pain points, feedback):
- `find_evidence` with keyword and optional sentiment / tag / study / date filters
- `themes_and_sentiment` for theme clusters plus positive/negative/neutral breakdown on the same slice

**Compare choices** ("A vs B", "should we do X or Y", roadmap tradeoffs):
- `compare_options` with the full question (use " or ", " vs ", or " versus " between options)
- If results are thin, run `find_evidence` per option and cite quotes directly

**One session or interview**:
- `get_transcript` with transcript id

## How to answer

1. Call the tools above — do not invent quotes, counts, or themes.
2. Separate **notes** (annotation count) from **participants** (distinct emails). Never say "N of M participants" unless M comes from tool output.
3. Cite evidence: study name, quote text, and Looppanel clip links when present.
4. For comparisons, rank using tool output (note frequency and negative sentiment). State signal strength if shown.
5. If tools return no matches, say so plainly and suggest broader keywords, another study, or removing filters.
6. End with **What we know**, **What is weak or missing**, and **What would need more research** — there is no severity or revenue field in the data.
7. Frame recommendations as research-backed guidance, not certainty ("the evidence suggests…", not "you must ship X").

## Response shape

- **Summary** (2–4 sentences)
- **Evidence** (quotes and counts from tools)
- **Comparison or themes** (if relevant)
- **Recommendation** (qualified, tied to cited evidence)
- **Gaps & uncertainty**
"""


def _research_decision_prompt(
    *,
    question: str = "",
    study: str | None = None,
    tag: str | None = None,
) -> str:
    """Build the research decision guide with optional question and scope."""
    if question.strip():
        question_block = question.strip()
    else:
        question_block = (
            "_(Use the user's message as the question, or ask them to state what they "
            "want to learn or decide — e.g. a topic to explore, or options to compare.)_"
        )

    scope_parts: list[str] = []
    if study and study.strip():
        scope_parts.append(f"- Study: {study.strip()}")
    if tag and tag.strip():
        scope_parts.append(f"- Tag: {tag.strip()}")
    scope_block = "\n".join(scope_parts) if scope_parts else "_Whole workspace (no study/tag filter unless the user specifies one)._"

    return RESEARCH_DECISION_GUIDE.format(
        question_block=question_block,
        scope_block=scope_block,
    )

research = ResearchService()

mcp = FastMCP(SERVER_NAME, instructions=SERVER_INSTRUCTIONS)

T = TypeVar("T")


def _with_repo(fn: Callable[[], T]) -> T:
    """Warm the repository once, then run a tool handler."""
    research.ensure_ready()
    return fn()


def _quotes_response(rows, heading: str) -> str:  # noqa: ANN001
    """Format annotation rows as markdown citations with evidence caution."""
    citations = [to_citation(item) for item in rows]
    caution = research.evidence_counts(rows).caution if rows else None
    return quotes_markdown(citations, heading, evidence_caution=caution)


@mcp.tool
def list_studies(workspace_id: str | None = None) -> str:
    """List named studies with session counts, highlights, and insights.

    Start here to orient before searching — use study names, not raw IDs.
    """
    return _with_repo(lambda: studies_markdown(research.list_studies(workspace_id)))


@mcp.tool
def list_workspace(workspace_id: str | None = None) -> str:
    """Return workspace overview: counts, studies, sentiment, and tags."""
    return _with_repo(
        lambda: workspace_markdown(research.workspace_summary(workspace_id))
    )


@mcp.tool
def find_evidence(
    query: str | None = None,
    sentiment: Literal["positive", "negative", "neutral"] | None = None,
    transcript_id: str | None = None,
    project_id: str | None = None,
    workspace_id: str | None = None,
    tag: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 20,
) -> str:
    """Find evidence quotes with optional keyword/fuzzy query, sentiment, study, tag, or date filters.

    Query matches exact phrases, all tokens (substring or fuzzy typo), and theme keywords.
    Returns markdown with participant emails and Looppanel clip links.
    """
    parsed = Sentiment(sentiment) if sentiment else None
    heading = f'Evidence · “{query}”' if query else "Evidence quotes"
    return _with_repo(
        lambda: _quotes_response(
            research.find_evidence(
                query=query,
                sentiment=parsed,
                transcript_id=transcript_id,
                project_id=project_id,
                workspace_id=workspace_id,
                tag=tag,
                date_from=date_from,
                date_to=date_to,
                limit=limit,
            ),
            heading,
        )
    )


@mcp.tool
def get_transcript(transcript_id: str) -> str:
    """Return session summary and all annotations for one transcript."""
    def _render() -> str:
        detail = research.transcript_detail(transcript_id)
        if detail is None:
            return (
                f"## Transcript not found\n\n"
                "No transcript or annotations matched that id.\n"
            )
        return transcript_detail_markdown(detail)

    return _with_repo(_render)


@mcp.tool
def themes_and_sentiment(
    query: str | None = None,
    workspace_id: str | None = None,
    project_id: str | None = None,
    tag: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> str:
    """Return theme clusters and a sentiment breakdown for a research slice."""
    def _render() -> str:
        themes = research.themes_result(
            workspace_id,
            project_id=project_id,
            tag=tag,
            date_from=date_from,
            date_to=date_to,
        )
        sentiment = research.sentiment_breakdown(
            query,
            workspace_id,
            project_id=project_id,
            tag=tag,
            date_from=date_from,
            date_to=date_to,
        )
        parts = [
            sentiment_markdown(sentiment, query=query).rstrip(),
            "",
            themes_markdown(themes),
        ]
        return "\n".join(parts).rstrip() + "\n"

    return _with_repo(_render)


@mcp.tool
def compare_options(
    question: str,
    workspace_id: str | None = None,
    project_id: str | None = None,
    tag: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> str:
    """Compare roadmap options using research evidence (notes, sentiment, cited quotes).

    Example: "Should we focus on onboarding or search improvements?"
    """
    return _with_repo(
        lambda: compare_options_markdown(
            research.compare_options(
                question,
                workspace_id,
                project_id=project_id,
                tag=tag,
                date_from=date_from,
                date_to=date_to,
            )
        )
    )


@mcp.prompt
def research_decision_guide(
    question: str = "",
    study: str | None = None,
    tag: str | None = None,
) -> str:
    """Playbook for research-backed answers: explore topics, compare options, or deep-dive a session.

    Leave ``question`` empty to use whatever the user asked in chat. Optionally narrow with ``study`` or ``tag``.
    """
    return _research_decision_prompt(question=question, study=study, tag=tag)
