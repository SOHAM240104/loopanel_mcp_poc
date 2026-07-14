from __future__ import annotations

from loopanel_mcp.config import DEFAULT_QUOTE_LIMIT, DEFAULT_WORKSPACE_ID
from loopanel_mcp.domain.models import (
    Annotation,
    Sentiment,
    SentimentBreakdownResult,
    SentimentCounts,
    ThemeCluster,
    ThemeClusterView,
    ThemesResult,
    WorkspaceSummary,
)
from loopanel_mcp.domain.themes import OTHER_THEME, THEME_CATALOG, score_text
from loopanel_mcp.formatting.citations import to_citation
from loopanel_mcp.repository.base import AnnotationRepository
from loopanel_mcp.repository.tinydb_repo import get_repository


class ResearchService:
    """Read-side research operations over an annotation repository."""

    def __init__(self, repo: AnnotationRepository | None = None) -> None:
        self._repo = repo or get_repository()

    def ensure_ready(self) -> None:
        self._repo.ensure_ready()

    def list_annotations(self, workspace_id: str | None = None) -> list[Annotation]:
        return self._repo.list_all(workspace_id)

    def sentiment_counts(self, annotations: list[Annotation]) -> SentimentCounts:
        return self._sentiment_counts(annotations)

    def workspace_summary(self, workspace_id: str | None = None) -> WorkspaceSummary:
        rows = self._repo.list_all(workspace_id)
        counts = self._sentiment_counts(rows)
        transcripts = sorted({row.transcript_id for row in rows})
        return WorkspaceSummary(
            workspace_id=workspace_id or DEFAULT_WORKSPACE_ID,
            annotation_count=len(rows),
            transcripts=transcripts,
            sentiment=counts,
            themes_available=[theme.title for theme in THEME_CATALOG],
        )

    def search(
        self,
        query: str,
        workspace_id: str | None = None,
    ) -> list[Annotation]:
        pool = self._repo.list_all(workspace_id)
        needle = query.lower().strip()
        if not needle:
            return pool

        hits: list[Annotation] = []
        seen: set[str] = set()

        for annotation in pool:
            if self._matches_query(annotation, needle):
                if annotation.id not in seen:
                    hits.append(annotation)
                    seen.add(annotation.id)
        return hits

    def find_quotes(
        self,
        *,
        query: str | None = None,
        sentiment: Sentiment | None = None,
        transcript_id: str | None = None,
        workspace_id: str | None = None,
        limit: int = DEFAULT_QUOTE_LIMIT,
    ) -> list[Annotation]:
        rows = (
            self.search(query, workspace_id)
            if query
            else self._repo.list_all(workspace_id)
        )
        if sentiment is not None:
            rows = [row for row in rows if row.data == sentiment]
        if transcript_id is not None:
            rows = [row for row in rows if row.transcript_id == transcript_id]
        return rows[: max(1, limit)]

    def transcript(self, transcript_id: str) -> list[Annotation]:
        return self._repo.list_by_transcript(transcript_id)

    def sentiment_breakdown(
        self,
        query: str | None = None,
        workspace_id: str | None = None,
    ) -> SentimentBreakdownResult:
        rows = self.search(query, workspace_id) if query else self._repo.list_all(workspace_id)
        counts = self._sentiment_counts(rows)
        return SentimentBreakdownResult(total=len(rows), sentiment=counts)

    def synthesize_themes(self, workspace_id: str | None = None) -> list[ThemeCluster]:
        pool = self._repo.list_all(workspace_id)
        used: set[str] = set()
        clusters: list[ThemeCluster] = []

        for definition in THEME_CATALOG:
            scored = sorted(
                (
                    (annotation, score_text(annotation.text, definition.keywords))
                    for annotation in pool
                ),
                key=lambda item: item[1],
                reverse=True,
            )
            quotes = [
                annotation
                for annotation, score in scored
                if score > 0 and annotation.id not in used
            ]
            if not quotes:
                continue
            for quote in quotes:
                used.add(quote.id)
            clusters.append(
                ThemeCluster(
                    id=definition.id,
                    title=definition.title,
                    summary=definition.summary,
                    sentiment=self._sentiment_counts(quotes).dominant(),
                    quotes=quotes,
                )
            )

        leftovers = [annotation for annotation in pool if annotation.id not in used]
        if leftovers:
            clusters.append(
                ThemeCluster(
                    id=OTHER_THEME.id,
                    title=OTHER_THEME.title,
                    summary=OTHER_THEME.summary,
                    sentiment=Sentiment.NEUTRAL,
                    quotes=leftovers,
                )
            )
        return clusters

    def themes_result(self, workspace_id: str | None = None) -> ThemesResult:
        clusters = self.synthesize_themes(workspace_id)
        return ThemesResult(
            theme_count=len(clusters),
            themes=[
                ThemeClusterView(
                    id=cluster.id,
                    title=cluster.title,
                    summary=cluster.summary,
                    sentiment=cluster.sentiment,
                    quote_count=len(cluster.quotes),
                    quotes=[to_citation(quote) for quote in cluster.quotes],
                )
                for cluster in clusters
            ],
        )

    def filter_themes_by_ids(
        self,
        clusters: list[ThemeCluster],
        annotation_ids: set[str],
    ) -> list[ThemeCluster]:
        filtered: list[ThemeCluster] = []
        for cluster in clusters:
            quotes = [quote for quote in cluster.quotes if quote.id in annotation_ids]
            if not quotes:
                continue
            filtered.append(
                ThemeCluster(
                    id=cluster.id,
                    title=cluster.title,
                    summary=cluster.summary,
                    sentiment=self._sentiment_counts(quotes).dominant(),
                    quotes=quotes,
                )
            )
        return filtered

    def theme_title_for(self, annotation: Annotation) -> str:
        best_title = OTHER_THEME.title
        best_score = 0
        for definition in THEME_CATALOG:
            score = score_text(annotation.text, definition.keywords)
            if score > best_score:
                best_score = score
                best_title = definition.title
        return best_title if best_score > 0 else OTHER_THEME.title

    @staticmethod
    def _sentiment_counts(annotations: list[Annotation]) -> SentimentCounts:
        counts = SentimentCounts()
        for annotation in annotations:
            if annotation.data is Sentiment.POSITIVE:
                counts.positive += 1
            elif annotation.data is Sentiment.NEGATIVE:
                counts.negative += 1
            else:
                counts.neutral += 1
        return counts

    @staticmethod
    def _matches_query(annotation: Annotation, needle: str) -> bool:
        blob = " ".join(
            [
                annotation.text,
                annotation.data.value,
                annotation.file_name,
                annotation.transcript_id,
            ]
        ).lower()
        if needle in blob:
            return True
        for definition in THEME_CATALOG:
            title_hit = needle in definition.title.lower()
            keyword_hit = any(
                keyword in needle or needle in keyword for keyword in definition.keywords
            )
            if (title_hit or keyword_hit) and score_text(
                annotation.text, definition.keywords
            ) > 0:
                return True
        return False
