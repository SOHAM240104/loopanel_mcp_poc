from __future__ import annotations

import re

from loopanel_mcp.domain.models import Citation

_UNSAFE = re.compile(r"[^A-Za-z0-9 \-]")


def clip(text: str, limit: int = 90) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    return normalized[: max(1, limit - 3)].rstrip() + "..."


def label_safe(label: str, limit: int = 40) -> str:
    cleaned = (
        label.replace("&", " and ")
        .replace(":", "-")
        .replace("'", "")
        .replace('"', "")
        .replace("(", " ")
        .replace(")", " ")
        .replace("/", "-")
        .replace(".", " ")
        .replace("_", "-")
        .replace("#", " ")
    )
    cleaned = _UNSAFE.sub(" ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip() or "item"
    return clip(cleaned, limit)


def quotes_markdown(
    citations: list[Citation],
    heading: str = "Evidence",
    *,
    evidence_caution: str | None = None,
) -> str:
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
        lines.extend(
            [
                f"### [{citation.sentiment.value}] {title} · {citation.timestamp}",
                "",
                f"> “{citation.quote}”",
                "",
            ]
        )
        meta = [
            f"- Study: **{citation.project_name}**" if citation.project_name else None,
            f"- Participant email: `{citation.email}`" if citation.email else None,
            f"- Tags: {', '.join(f'`{t}`' for t in citation.tags)}" if citation.tags else None,
            f"- Question: {citation.question_text}" if citation.question_text else None,
            f"- Video: `{citation.video}`",
            f"- Transcript: `{citation.transcript_id}`",
            f"- Range: {citation.timestamp_range}",
            f"- Id: `{citation.id}`",
        ]
        lines.extend([line for line in meta if line])
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def projects_markdown(cards: list, heading: str = "Studies") -> str:
    if not cards:
        return f"## {heading}\n\nNo projects found.\n"

    lines = [f"## {heading}", "", f"**{len(cards)}** project(s):", ""]
    for card in cards:
        emoji = f"{card.emoji} " if card.emoji else ""
        lines.append(f"### {emoji}{card.name}")
        lines.append("")
        lines.append(f"- Id: `{card.id}`")
        if card.created_on:
            lines.append(f"- Created: `{card.created_on}`")
        lines.append(
            f"- Sessions/transcripts: {card.session_count} / {card.transcript_count}"
        )
        lines.append(f"- Notes: {card.annotation_count}")
        if card.insight:
            lines.append(f"- Insight: {card.insight}")
        if card.summary_highlights:
            lines.append("- Session highlights:")
            for highlight in card.summary_highlights:
                lines.append(f"  - {highlight}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def transcript_detail_markdown(detail, heading: str | None = None) -> str:
    from loopanel_mcp.formatting.citations import to_citation

    t = detail.transcript
    title = heading or f"Session · {t.user_name or t.id}"
    lines = [f"## {title}", ""]
    if detail.project_name:
        lines.append(f"**Study:** {detail.project_name}")
    lines.append(f"**Transcript:** `{t.id}`")
    if t.file_name:
        lines.append(f"**File:** `{t.file_name}`")
    if t.created_on:
        lines.append(f"**Date:** `{t.created_on}`")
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


def ascii_bars(items: list[tuple[str, int]]) -> str:
    if not items:
        return "_No data._"
    max_value = max(value for _, value in items) or 1
    width = 20
    rows = []
    for label, value in items:
        filled = max(1, round((value / max_value) * width)) if value else 0
        rows.append(f"`{label[:28]:<28}` {'█' * filled}{'░' * (width - filled)} {value}")
    return "\n".join(rows)
