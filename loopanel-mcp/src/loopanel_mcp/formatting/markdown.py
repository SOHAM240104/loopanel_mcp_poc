from __future__ import annotations

import re

from loopanel_mcp.domain.models import Citation

_UNSAFE = re.compile(r"[^A-Za-z0-9 \-]")


def clip(text: str, limit: int = 90) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    return normalized[: max(1, limit - 3)].rstrip() + "..."


def mermaid_safe(label: str, limit: int = 40) -> str:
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


def quotes_markdown(citations: list[Citation], heading: str = "Evidence") -> str:
    if not citations:
        return f"## {heading}\n\nNo matching quotes.\n"

    lines = [f"## {heading}", "", f"Found **{len(citations)}** citations:", ""]
    for citation in citations:
        lines.extend(
            [
                f"### [{citation.sentiment.value}] {citation.timestamp}",
                "",
                f"> “{citation.quote}”",
                "",
                f"- Video: `{citation.video}`",
                f"- Transcript: `{citation.transcript_id}`",
                f"- Range: {citation.timestamp_range}",
                f"- Id: `{citation.id}`",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def mermaid_fence(lines: list[str]) -> str:
    return "\n".join(["```mermaid", *lines, "```"])


def tree_diagram(title: str, branches: list[tuple[str, list[str]]]) -> list[str]:
    lines = ["graph TD", f'  root["{mermaid_safe(title, 28)}"]']
    for b_index, (branch, leaves) in enumerate(branches):
        bid = f"b{b_index}"
        lines.append(f'  {bid}["{mermaid_safe(branch, 28)}"]')
        lines.append(f"  root --> {bid}")
        for l_index, leaf in enumerate(leaves):
            lid = f"b{b_index}l{l_index}"
            lines.append(f'  {lid}["{mermaid_safe(leaf, 32)}"]')
            lines.append(f"  {bid} --> {lid}")
    return lines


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
