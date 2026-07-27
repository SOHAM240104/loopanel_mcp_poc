from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import re

from loopanel_mcp.config import MAX_TIMELINE_POINTS
from loopanel_mcp.domain.models import Annotation, Sentiment
from loopanel_mcp.formatting.citations import to_citation
from loopanel_mcp.formatting.markdown import ascii_bars, clip, label_safe
from loopanel_mcp.formatting.urls import data_url
from loopanel_mcp.services.charts.render import (
    render_bars,
    render_dashboard,
    render_grouped_compare,
    render_pie,
    render_timeline,
)
from loopanel_mcp.services.research import ResearchService


def _notes_line(research: ResearchService, rows: list[Annotation]) -> str:
    evidence = research.evidence_counts(rows)
    return (
        f"_{evidence.note_count} note(s) · {evidence.participant_count} participant(s)_\n\n"
        f"_{evidence.caution}_"
    )


class ChartType(StrEnum):
    PIE = "pie"
    THEME_BAR = "theme_bar"
    TIMELINE = "timeline"
    COMPARE = "compare"
    RANKED = "ranked"
    DEFAULT = "default"


@dataclass(frozen=True)
class ChartArtifact:
    chart_type: ChartType
    markdown: str
    png: bytes
    open_url: str


_STOPWORDS = frozenset(
    {
        "what", "whats", "what's", "how", "how's", "show", "me", "the", "a", "an",
        "of", "for", "about", "chart", "graph", "pie", "bar", "timeline", "compare",
        "vs", "versus", "top", "most", "ranked", "sentiment", "mood", "theme",
        "themes", "topic", "when", "during", "which", "interview", "transcript",
        "biggest", "mix", "overall", "is", "are", "do", "does", "users", "say",
        "said", "quotes", "negative", "positive", "call", "appear",
    }
)


class ChartRouter:
    def detect(self, question: str) -> ChartType:
        q = question.lower()
        if any(t in q for t in ("when", "during", "timestamp", "timeline", "where in the call")):
            return ChartType.TIMELINE
        if any(t in q for t in ("compare", " vs ", "versus", "which interview", "which transcript")):
            return ChartType.COMPARE
        if any(t in q for t in ("top", "most", "ranked", "worst", "biggest pain")):
            return ChartType.RANKED
        if any(t in q for t in ("theme", "topic", "about ", "biggest theme")):
            return ChartType.THEME_BAR
        if any(
            t in q
            for t in (
                "sentiment", "mood", "positive", "negative", "neutral",
                "how's sentiment", "how is sentiment",
            )
        ):
            return ChartType.PIE
        return ChartType.DEFAULT


class ChartService:
    def __init__(self, research: ResearchService | None = None) -> None:
        self._research = research or ResearchService()
        self._router = ChartRouter()

    def generate(self, question: str, title: str | None = None) -> ChartArtifact:
        chart_type = self._router.detect(question)
        rows = self._scope_rows(question)
        heading = title or f"Research chart — {chart_type.value}"

        builders = {
            ChartType.PIE: self._pie,
            ChartType.THEME_BAR: self._theme_bar,
            ChartType.COMPARE: self._compare,
            ChartType.TIMELINE: self._timeline,
            ChartType.RANKED: self._ranked,
            ChartType.DEFAULT: self._dashboard,
        }
        if chart_type is ChartType.COMPARE:
            body, png = self._compare(rows or self._research.list_annotations(), heading)
        else:
            body, png = builders[chart_type](rows, heading)

        open_url = data_url("image/png", png)
        markdown = (
            f"**Chart:** `{chart_type.value}` — “{question}”\n\n"
            f"{body}\n"
            f"**Open chart:** [Click to open PNG]({open_url})\n"
        )
        return ChartArtifact(
            chart_type=chart_type,
            markdown=markdown,
            png=png,
            open_url=open_url,
        )

    def _scope_rows(self, question: str) -> list[Annotation]:
        tokens = [
            t
            for t in re.findall(r"[a-z0-9']+", question.lower())
            if t not in _STOPWORDS and len(t) > 2
        ]
        if not tokens:
            return self._research.list_annotations()
        return self._research.search(" ".join(tokens[:4])) or self._research.list_annotations()

    def _pie(self, rows: list[Annotation], title: str) -> tuple[str, bytes]:
        counts = self._research.sentiment_counts(rows)
        slices = [
            ("Negative", counts.negative),
            ("Positive", counts.positive),
            ("Neutral", counts.neutral),
        ]
        body = f"## {title}\n\n{_notes_line(self._research, rows)}\n\n{ascii_bars(slices)}\n"
        return body, render_pie("Sentiment mix", slices)

    def _theme_bar(self, rows: list[Annotation], title: str) -> tuple[str, bytes]:
        items, themes = self._theme_items(rows)
        table = ["| Theme | Notes | Lean |", "| --- | ---: | --- |"]
        for theme in themes:
            table.append(
                f"| {theme.title} | {len(theme.quotes)} | {theme.sentiment.value} |"
            )
        body = (
            f"## {title}\n\n{_notes_line(self._research, rows)}\n\n"
            f"{ascii_bars([(label_safe(k, 24), v) for k, v in items])}\n\n"
            + "\n".join(table)
            + "\n"
        )
        return body, render_bars("Theme volume", items)

    def _compare(self, rows: list[Annotation], title: str) -> tuple[str, bytes]:
        by_transcript: dict[str, dict[Sentiment, int]] = {}
        for row in rows:
            bucket = by_transcript.setdefault(
                row.transcript_id,
                {Sentiment.POSITIVE: 0, Sentiment.NEGATIVE: 0, Sentiment.NEUTRAL: 0},
            )
            bucket[row.data] += 1

        lines = [
            f"## {title}",
            "",
            "| Transcript | Neg | Pos | Neu | Total |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        compare_rows: list[tuple[str, int, int, int]] = []
        for transcript_id, counts in by_transcript.items():
            short = transcript_id[:8]
            total = sum(counts.values())
            lines.append(
                f"| `{short}` | {counts[Sentiment.NEGATIVE]} | "
                f"{counts[Sentiment.POSITIVE]} | {counts[Sentiment.NEUTRAL]} | {total} |"
            )
            compare_rows.append(
                (
                    f"t-{short}",
                    counts[Sentiment.NEGATIVE],
                    counts[Sentiment.POSITIVE],
                    counts[Sentiment.NEUTRAL],
                )
            )
        return "\n".join(lines) + "\n", render_grouped_compare(
            "Sentiment by transcript", compare_rows
        )

    def _timeline(self, rows: list[Annotation], title: str) -> tuple[str, bytes]:
        ordered = sorted(rows, key=lambda row: row.start_ms)[:MAX_TIMELINE_POINTS]
        points = [
            (row.start_ms / 60_000, row.data.value, clip(row.text, 24))
            for row in ordered
        ]
        table = ["| Time | Sentiment | Quote |", "| --- | --- | --- |"]
        for row in ordered:
            citation = to_citation(row)
            table.append(
                f"| {citation.timestamp} | {citation.sentiment.value} | "
                f"{clip(citation.quote, 80)} |"
            )
        body = f"## {title}\n\n" + "\n".join(table) + "\n"
        return body, render_timeline("Moments in the call", points)

    def _ranked(self, rows: list[Annotation], title: str) -> tuple[str, bytes]:
        negatives = [row for row in rows if row.data is Sentiment.NEGATIVE] or rows
        theme_counts: dict[str, int] = {}
        for row in negatives:
            key = self._research.theme_title_for(row)
            theme_counts[key] = theme_counts.get(key, 0) + 1
        top = sorted(theme_counts.items(), key=lambda item: item[1], reverse=True)[:6]
        cards = []
        for row in negatives[:5]:
            citation = to_citation(row)
            cards.append(
                f"- **[{citation.sentiment.value}]** `{citation.timestamp}` — "
                f"“{clip(citation.quote, 120)}”"
            )
        body = (
            f"## {title}\n\n"
            f"{_notes_line(self._research, rows)}\n\n"
            f"{ascii_bars([(label_safe(k, 24), v) for k, v in top])}\n\n"
            + "\n".join(cards)
            + "\n"
        )
        return body, render_bars("Top negative themes", top)

    def _dashboard(self, rows: list[Annotation], title: str) -> tuple[str, bytes]:
        counts = self._research.sentiment_counts(rows)
        slices = [
            ("Negative", counts.negative),
            ("Positive", counts.positive),
            ("Neutral", counts.neutral),
        ]
        items, _themes = self._theme_items(rows)
        body = f"## {title}\n\n{_notes_line(self._research, rows)}\n\n{ascii_bars(slices)}\n"
        return body, render_dashboard("Research overview", slices, items)

    def _theme_items(self, rows: list[Annotation]):
        ids = {row.id for row in rows}
        themes = self._research.filter_themes_by_ids(
            self._research.synthesize_themes(), ids
        ) or self._research.synthesize_themes()
        return [(theme.title, len(theme.quotes)) for theme in themes], themes
