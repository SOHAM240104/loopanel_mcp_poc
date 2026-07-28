"""Markdown formatters: turn domain objects into chat-friendly MCP tool output.

What: Converts annotations, project cards, and transcript details into polished
markdown strings the AI can render directly in chat.

How: Builds line lists with headings, blockquotes, clip links, and participant
emails. Citations map ``Annotation`` → ``Citation`` with human timestamps.
"""

from __future__ import annotations

from loopanel_mcp.config import LOOPANEL_APP_BASE_URL
from loopanel_mcp.models import (
    Citation,
    CompareOptionsResult,
    ProjectCard,
    SentimentBreakdownResult,
    ThemesResult,
    TranscriptDetail,
    WorkspaceSummary,
)


def ms_to_timestamp(ms: int) -> str:
    """Format milliseconds as ``M:SS`` for display in quote headers."""
    total_sec = max(0, int(ms)) // 1000
    minutes, seconds = divmod(total_sec, 60)
    return f"{minutes}:{seconds:02d}"


def clip_url(citation: Citation) -> str | None:
    """Build a Looppanel deep link for a timestamped note/clip."""
    if not LOOPANEL_APP_BASE_URL:
        return None
    if citation.project_id:
        return (
            f"{LOOPANEL_APP_BASE_URL}/workspace/{citation.workspace_id}"
            f"/project/{citation.project_id}/transcript/{citation.transcript_id}"
            f"?t={citation.start_ms}"
        )
    return (
        f"{LOOPANEL_APP_BASE_URL}/workspace/{citation.workspace_id}"
        f"/transcript/{citation.transcript_id}?t={citation.start_ms}"
    )


def _participant_label(email: str | None, *, transcript_id: str | None = None) -> str | None:
    """Return participant email, or transcript id when email is absent."""
    if email and email.strip():
        return email.strip()
    if transcript_id:
        return transcript_id
    return None


def to_citation(annotation) -> Citation:  # noqa: ANN001 — Annotation import avoids cycle
    """Map a Firestore annotation to a chat citation with display timestamps."""
    start = annotation.start_ms
    end = annotation.end_ms
    return Citation(
        id=annotation.id,
        quote=annotation.text,
        sentiment=annotation.data,
        color=annotation.color,
        timestamp=ms_to_timestamp(start),
        timestamp_range=f"{ms_to_timestamp(start)}–{ms_to_timestamp(end)}",
        start_ms=start,
        end_ms=end,
        video=annotation.file_name,
        transcript_id=annotation.transcript_id,
        workspace_id=annotation.workspace_id,
        type=annotation.type,
        project_id=annotation.project_id,
        project_name=annotation.project_name,
        tags=list(annotation.tags),
        email=annotation.email,
        question_text=annotation.question_text,
    )


def quotes_markdown(
    citations: list[Citation],
    heading: str = "Evidence",
    *,
    evidence_caution: str | None = None,
) -> str:
    """Render citations as a polished markdown evidence section."""
    if not citations:
        return (
            f"## {heading}\n\n"
            "No matching quotes.\n\n"
            "_Say this honestly — do not invent evidence._\n"
        )

    lines = [f"## {heading}", "", f"Found **{len(citations)}** note(s):", ""]
    if evidence_caution:
        lines.append(f"_{evidence_caution}_")
        lines.append("")

    for citation in citations:
        title = citation.project_name or citation.video
        clip = clip_url(citation)
        header = f"### [{citation.sentiment.value}] {title} · {citation.timestamp}"
        lines.extend(["", header, ""])
        if clip:
            lines.append(f"[▶ Open clip in Looppanel]({clip})")
            lines.append("")
        lines.extend([f"> “{citation.quote}”", ""])

        meta: list[str] = []
        if citation.project_name:
            meta.append(f"- Study: **{citation.project_name}**")
        participant = _participant_label(citation.email, transcript_id=citation.transcript_id)
        if participant:
            meta.append(f"- Participant: {participant}")
        if citation.tags:
            meta.append(f"- Tags: {', '.join(f'`{t}`' for t in citation.tags)}")
        if citation.question_text:
            meta.append(f"- Question: {citation.question_text}")
        meta.append(f"- Moment: {citation.timestamp_range}")
        lines.extend(meta)
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def studies_markdown(cards: list[ProjectCard], heading: str = "Studies") -> str:
    """Render enriched project cards as a markdown study list."""
    if not cards:
        return f"## {heading}\n\nNo studies found.\n"

    lines = [f"## {heading}", "", f"**{len(cards)}** study/studies:", ""]
    for card in cards:
        emoji = f"{card.emoji} " if card.emoji else ""
        lines.append(f"### {emoji}{card.name}")
        lines.append("")
        if card.created_on:
            lines.append(f"- Created: {card.created_on[:10]}")
        lines.append(
            f"- Sessions: {card.session_count} · Transcripts: {card.transcript_count} · Notes: {card.annotation_count}"
        )
        if card.insight:
            lines.append(f"- Insight: _{card.insight}_")
        if card.summary_highlights:
            lines.append("- Highlights:")
            for highlight in card.summary_highlights:
                lines.append(f"  - {highlight}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def workspace_markdown(summary: WorkspaceSummary) -> str:
    """Render workspace overview as readable markdown."""
    s = summary.sentiment
    total_sent = s.positive + s.negative + s.neutral
    neg_pct = round(100 * s.negative / total_sent) if total_sent else 0
    pos_pct = round(100 * s.positive / total_sent) if total_sent else 0

    lines = [
        "## Workspace overview",
        "",
        f"- **Notes:** {summary.annotation_count}",
        f"- **Participants:** {summary.participant_count}",
        f"- **Studies:** {summary.project_count}",
        f"- **Sessions:** {summary.transcript_count}",
        "",
        "### Sentiment",
        "",
        f"- Negative: **{s.negative}** ({neg_pct}%)",
        f"- Positive: **{s.positive}** ({pos_pct}%)",
        f"- Neutral: **{s.neutral}**",
        "",
    ]
    if summary.projects:
        lines.extend(["### Studies", ""])
        for name in summary.projects:
            lines.append(f"- {name}")
        lines.append("")
    if summary.tags_available:
        lines.extend(
            [
                "### Tags",
                "",
                ", ".join(f"`{tag}`" for tag in summary.tags_available),
                "",
            ]
        )
    if summary.evidence:
        lines.extend([f"_{summary.evidence.caution}_", ""])
    lines.append(f"_{summary.count_caution}_")
    lines.append("")
    return "\n".join(lines)


def sentiment_markdown(result: SentimentBreakdownResult, *, query: str | None = None) -> str:
    """Render sentiment breakdown as a markdown summary with a simple bar."""
    s = result.sentiment
    total = result.total
    heading = f"Sentiment{f' · “{query}”' if query else ''}"
    lines = [f"## {heading}", "", f"**{total}** matching note(s)", ""]

    if total:
        neg_bar = "█" * min(s.negative, 20)
        pos_bar = "▓" * min(s.positive, 20)
        neu_bar = "░" * min(s.neutral, 20)
        lines.extend(
            [
                f"- Negative ({s.negative}): `{neg_bar}`",
                f"- Positive ({s.positive}): `{pos_bar}`",
                f"- Neutral ({s.neutral}): `{neu_bar}`",
                "",
            ]
        )
    if result.evidence:
        lines.extend([f"_{result.evidence.caution}_", ""])
    return "\n".join(lines).rstrip() + "\n"


def themes_markdown(result: ThemesResult, *, max_quotes_per_theme: int = 2) -> str:
    """Render theme clusters as markdown with sample quotes."""
    if not result.themes:
        return "## Themes\n\nNo themes found for this slice.\n"

    lines = [f"## Themes ({result.theme_count})", ""]
    if result.evidence:
        lines.extend([f"_{result.evidence.caution}_", ""])

    for theme in result.themes:
        lines.extend(
            [
                "",
                f"### {theme.title} · {theme.quote_count} note(s) · [{theme.sentiment.value}]",
                "",
                f"_{theme.summary}_",
                "",
            ]
        )
        for citation in theme.quotes[:max_quotes_per_theme]:
            clip = clip_url(citation)
            participant = _participant_label(citation.email, transcript_id=citation.transcript_id)
            study = citation.project_name or "Unknown study"
            lines.append(f"- **[{citation.sentiment.value}]** {study} · {citation.timestamp}")
            if clip:
                lines.append(f"  [▶ Open clip]({clip})")
            lines.append(f"  > “{citation.quote}”")
            if participant:
                lines.append(f"  _{participant}_")
        if theme.quote_count > max_quotes_per_theme:
            lines.append(f"  _…and {theme.quote_count - max_quotes_per_theme} more note(s)_")
    lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def compare_options_markdown(result: CompareOptionsResult) -> str:
    """Render a ranked option comparison table with top quotes per option."""
    lines = [
        "## Research-backed option comparison",
        "",
        f"**Question:** {result.question}",
        "",
        "| Rank | Option | Signal | Notes | Participants | Negative |",
        "| ---: | --- | --- | ---: | ---: | ---: |",
    ]
    for option in result.options:
        lines.append(
            f"| {option.rank} | **{option.label}** | {option.signal} "
            f"| {option.note_count} | {option.participant_count} | {option.negative_count} |"
        )
    lines.extend(["", "### Top evidence by option", ""])

    for option in result.options:
        lines.extend([f"#### #{option.rank} — {option.label}", ""])
        if not option.top_quotes:
            lines.append("_No matching quotes — do not invent evidence._")
            lines.append("")
            continue
        for citation in option.top_quotes:
            clip = clip_url(citation)
            study = citation.project_name or citation.video
            lines.append(
                f"- **[{citation.sentiment.value}]** {study} · {citation.timestamp}"
            )
            if clip:
                lines.append(f"  [▶ Open clip]({clip})")
            lines.append(f"  > “{citation.quote}”")
            participant = _participant_label(citation.email, transcript_id=citation.transcript_id)
            if participant:
                lines.append(f"  _{participant}_")
        lines.append("")

    if result.evidence:
        lines.extend(["", f"_{result.evidence.caution}_"])
    lines.extend(["", f"_{result.uncertainty}_", ""])
    return "\n".join(lines)


def transcript_detail_markdown(detail: TranscriptDetail, heading: str | None = None) -> str:
    """Render a full transcript view: metadata, AI summary, then all annotations."""
    t = detail.transcript
    title = heading or f"Session · {t.user_name or t.file_name or t.id}"
    lines = [f"## {title}", ""]
    if detail.project_name:
        lines.append(f"**Study:** {detail.project_name}")
    if t.created_on:
        lines.append(f"**Date:** {t.created_on[:10]}")
    if t.user_name:
        lines.append(f"**Participant:** {t.user_name}")
    if t.speaker_list:
        lines.append(f"**Speakers:** {', '.join(t.speaker_list)}")
    lines.append(f"**Notes:** {detail.annotation_count}")
    lines.append("")
    if detail.summary_short or detail.summary:
        lines.append("### Summary")
        lines.append("")
        if detail.summary_short:
            lines.append(f"**TL;DR:** {detail.summary_short}")
            lines.append("")
        if detail.summary:
            lines.append(detail.summary)
            lines.append("")

    citations = [to_citation(item) for item in detail.annotations]
    lines.append(quotes_markdown(citations, "Annotations").rstrip())
    lines.append("")
    return "\n".join(lines)
