from __future__ import annotations

from loopanel_mcp.config import MAX_DECK_QUOTES_PER_THEME
from loopanel_mcp.domain.models import Annotation, ThemeCluster
from loopanel_mcp.formatting.citations import to_citation
from loopanel_mcp.formatting.markdown import clip, quotes_markdown
from loopanel_mcp.services.charts import ChartService
from loopanel_mcp.services.research import ResearchService


class ArtifactService:
    """In-chat presentation and evidence-pack generators."""

    def __init__(
        self,
        research: ResearchService | None = None,
        charts: ChartService | None = None,
    ) -> None:
        self._research = research or ResearchService()
        self._charts = charts or ChartService(self._research)

    def presentation(
        self,
        *,
        title: str = "From interviews to decisions",
        subtitle: str = (
            "Gamma-style research deck · insight cards · all inside chat"
        ),
        focus_query: str | None = None,
    ) -> str:
        themes, annotations = self._resolve_scope(focus_query)
        counts = self._research.sentiment_counts(annotations)
        slides: list[str] = [
            "\n".join(
                [
                    f"# {title}",
                    "",
                    f"*{subtitle}*",
                    "",
                    "| Evidence | Themes | Negative | Positive |",
                    "| ---: | ---: | ---: | ---: |",
                    (
                        f"| {len(annotations)} | {len(themes)} | "
                        f"{counts.negative} | {counts.positive} |"
                    ),
                    "",
                    "---",
                    "",
                ]
            )
        ]

        overview = []
        for theme in themes[:4]:
            overview.append(
                f"### {theme.title}\n> {theme.summary}\n\n"
                f"`{theme.sentiment.value}` · {len(theme.quotes)} quotes\n"
            )
        slides.append(
            "\n".join(
                [
                    "## Slide 2 · Overview",
                    "",
                    "What the research is saying:",
                    "",
                    *overview,
                    "---",
                    "",
                ]
            )
        )

        slide_no = 3
        for theme in themes:
            if theme.id == "research-context":
                continue
            cards: list[str] = []
            for quote in theme.quotes[:MAX_DECK_QUOTES_PER_THEME]:
                citation = to_citation(quote)
                cards.extend(
                    [
                        f"#### {citation.sentiment.value} · {citation.timestamp}",
                        "",
                        f"> “{citation.quote}”",
                        "",
                        (
                            f"*Source: {citation.video} · "
                            f"transcript `{citation.transcript_id}`*"
                        ),
                        "",
                    ]
                )
            slides.append(
                "\n".join(
                    [
                        f"## Slide {slide_no} · {theme.title}",
                        "",
                        theme.summary,
                        "",
                        *cards,
                        "---",
                        "",
                    ]
                )
            )
            slide_no += 1

        actionable = [t for t in themes if t.id != "research-context"][:4]
        recommendations = [
            f"{i}. **Address {theme.title}** — {theme.summary}"
            for i, theme in enumerate(actionable, start=1)
        ]
        appendix = []
        for quote in annotations[:8]:
            citation = to_citation(quote)
            appendix.append(
                f"- **[{citation.sentiment.value}]** “{clip(citation.quote, 100)}” "
                f"— `{citation.timestamp}` · `{citation.id}`"
            )
        slides.append(
            "\n".join(
                [
                    f"## Slide {slide_no} · Recommendations",
                    "",
                    *recommendations,
                    "",
                    "---",
                    "",
                    f"## Slide {slide_no + 1} · Source trail",
                    "",
                    *appendix,
                    "",
                    "_End of deck · all content stayed in chat_",
                    "",
                ]
            )
        )
        return "\n".join(slides).rstrip() + "\n"

    def evidence_pack(self, focus_query: str | None = None) -> tuple[str, bytes]:
        themes, _annotations = self._resolve_scope(focus_query)
        question = focus_query or "What are the biggest themes and overall sentiment?"
        chart = self._charts.generate(question, title="Evidence pack · chart")
        citations = [
            to_citation(quote)
            for theme in themes[:3]
            for quote in theme.quotes[:2]
        ][:6]
        theme_lines = [
            (
                f"- **{theme.title}** ({theme.sentiment.value}, "
                f"{len(theme.quotes)} quotes): {theme.summary}"
            )
            for theme in themes[:5]
        ]
        body = "\n".join(
            [
                "# Evidence pack (PRD-ready)",
                "",
                f"_Focus:_ {question}",
                "",
                "## Themes",
                "",
                *theme_lines,
                "",
                "## Chart",
                "",
                f"**Open chart:** [Click to open PNG]({chart.open_url})",
                "",
                chart.markdown,
                "",
                "## Top citations",
                "",
                quotes_markdown(citations, "Cited evidence"),
            ]
        )
        return body.rstrip() + "\n", chart.png

    def _resolve_scope(
        self, focus_query: str | None
    ) -> tuple[list[ThemeCluster], list[Annotation]]:
        themes = self._research.synthesize_themes()
        annotations = self._research.list_annotations()
        if not focus_query:
            return themes, annotations
        scoped = self._research.search(focus_query) or annotations
        ids = {annotation.id for annotation in scoped}
        filtered = self._research.filter_themes_by_ids(themes, ids)
        return filtered or themes, scoped
