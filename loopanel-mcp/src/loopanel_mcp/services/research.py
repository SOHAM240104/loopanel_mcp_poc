from __future__ import annotations

from datetime import datetime

from loopanel_mcp.config import DEFAULT_QUOTE_LIMIT, DEFAULT_WORKSPACE_ID
from loopanel_mcp.domain.entities import ProjectCard, Transcript, TranscriptDetail
from loopanel_mcp.domain.models import (
    Annotation,
    EvidenceCounts,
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
from loopanel_mcp.repository.tinydb_repo import TinyDBAnnotationRepository, get_repository


class ResearchService:
    """Read-side research operations over the multi-table workspace store."""

    def __init__(self, repo: TinyDBAnnotationRepository | None = None) -> None:
        self._repo = repo or get_repository()

    def ensure_ready(self) -> None:
        self._repo.ensure_ready()

    def list_annotations(self, workspace_id: str | None = None) -> list[Annotation]:
        return self._repo.list_all(workspace_id)

    def sentiment_counts(self, annotations: list[Annotation]) -> SentimentCounts:
        return self._sentiment_counts(annotations)

    def evidence_counts(self, annotations: list[Annotation]) -> EvidenceCounts:
        return self._evidence_counts(annotations)

    def workspace_summary(self, workspace_id: str | None = None) -> WorkspaceSummary:
        rows = self._repo.list_all(workspace_id)
        projects = self._repo.list_projects(workspace_id)
        transcripts = self._repo.list_transcripts(workspace_id=workspace_id)
        tags = self._repo.list_tags(workspace_id)
        counts = self._sentiment_counts(rows)
        evidence = self._evidence_counts(rows)
        return WorkspaceSummary(
            workspace_id=workspace_id or DEFAULT_WORKSPACE_ID,
            annotation_count=len(rows),
            participant_count=evidence.participant_count,
            project_count=len(projects),
            transcript_count=len(transcripts),
            projects=[project.name for project in projects],
            transcripts=sorted({row.id for row in transcripts} | {row.transcript_id for row in rows}),
            sentiment=counts,
            themes_available=[theme.title for theme in THEME_CATALOG],
            tags_available=sorted({tag.name for tag in tags}),
            evidence=evidence,
        )

    def list_projects(self, workspace_id: str | None = None) -> list[ProjectCard]:
        projects = self._repo.list_projects(workspace_id)
        annotations = self._repo.list_all(workspace_id)
        cards: list[ProjectCard] = []
        for project in projects:
            project_anns = [a for a in annotations if a.project_id == project.id]
            transcripts = self._repo.list_transcripts(project_id=project.id)
            summaries = self._repo.list_summaries(project_id=project.id)
            insights = self._repo.list_insights(project_id=project.id)
            cards.append(
                ProjectCard(
                    id=project.id,
                    name=project.name,
                    emoji=project.emoji,
                    created_on=project.created_on,
                    session_count=project.session_count,
                    transcript_count=len(transcripts),
                    annotation_count=len(project_anns),
                    summary_highlights=[s.summary_short for s in summaries[:3]],
                    insight=insights[0].text if insights else None,
                )
            )
        return cards

    def search(
        self,
        query: str,
        workspace_id: str | None = None,
        *,
        project_id: str | None = None,
        tag: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[Annotation]:
        pool = self._filter_pool(
            workspace_id=workspace_id,
            project_id=project_id,
            tag=tag,
            date_from=date_from,
            date_to=date_to,
        )
        needle = query.lower().strip()
        if not needle:
            return pool

        hits: list[Annotation] = []
        seen: set[str] = set()
        for annotation in pool:
            if self._matches_query(annotation, needle) and annotation.id not in seen:
                hits.append(annotation)
                seen.add(annotation.id)
        return hits

    def find_quotes(
        self,
        *,
        query: str | None = None,
        sentiment: Sentiment | None = None,
        transcript_id: str | None = None,
        project_id: str | None = None,
        tag: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        workspace_id: str | None = None,
        limit: int = DEFAULT_QUOTE_LIMIT,
    ) -> list[Annotation]:
        if query:
            rows = self.search(
                query,
                workspace_id,
                project_id=project_id,
                tag=tag,
                date_from=date_from,
                date_to=date_to,
            )
        else:
            rows = self._filter_pool(
                workspace_id=workspace_id,
                project_id=project_id,
                tag=tag,
                date_from=date_from,
                date_to=date_to,
            )
        if sentiment is not None:
            rows = [row for row in rows if row.data == sentiment]
        if transcript_id is not None:
            rows = [row for row in rows if row.transcript_id == transcript_id]
        if limit <= 0:
            return rows
        return rows[:limit]

    def transcript_detail(self, transcript_id: str) -> TranscriptDetail | None:
        transcript = self._repo.get_transcript(transcript_id)
        anns = self._repo.list_by_transcript(transcript_id)
        if transcript is None and not anns:
            return None

        summary = self._repo.get_summary(transcript_id)
        if transcript is None:
            first = anns[0]
            transcript = Transcript(
                id=transcript_id,
                fileName=first.file_name,
                projectId=first.project_id or "",
                workspace_id=first.workspace_id,
                createdOn=first.created_on,
                noteCount=len(anns),
            )

        project = self._repo.get_project(transcript.project_id)
        return TranscriptDetail(
            transcript=transcript,
            project_name=project.name if project else (anns[0].project_name if anns else None),
            summary_short=summary.summary_short if summary else None,
            summary=summary.summary if summary else None,
            annotation_count=len(anns),
            annotations=anns,
        )

    def sentiment_breakdown(
        self,
        query: str | None = None,
        workspace_id: str | None = None,
        *,
        project_id: str | None = None,
        tag: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> SentimentBreakdownResult:
        if query:
            rows = self.search(
                query,
                workspace_id,
                project_id=project_id,
                tag=tag,
                date_from=date_from,
                date_to=date_to,
            )
        else:
            rows = self._filter_pool(
                workspace_id=workspace_id,
                project_id=project_id,
                tag=tag,
                date_from=date_from,
                date_to=date_to,
            )
        counts = self._sentiment_counts(rows)
        return SentimentBreakdownResult(
            total=len(rows),
            sentiment=counts,
            evidence=self._evidence_counts(rows),
        )

    def synthesize_themes(
        self,
        workspace_id: str | None = None,
        *,
        project_id: str | None = None,
        tag: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[ThemeCluster]:
        pool = self._filter_pool(
            workspace_id=workspace_id,
            project_id=project_id,
            tag=tag,
            date_from=date_from,
            date_to=date_to,
        )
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

    def themes_result(
        self,
        workspace_id: str | None = None,
        *,
        project_id: str | None = None,
        tag: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> ThemesResult:
        clusters = self.synthesize_themes(
            workspace_id,
            project_id=project_id,
            tag=tag,
            date_from=date_from,
            date_to=date_to,
        )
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

    def _filter_pool(
        self,
        *,
        workspace_id: str | None = None,
        project_id: str | None = None,
        tag: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[Annotation]:
        rows = self._repo.list_all(workspace_id)
        if project_id is not None:
            rows = [row for row in rows if row.project_id == project_id]
        if tag is not None:
            needle = tag.lower().strip()
            rows = [
                row
                for row in rows
                if any(needle == t.lower() or needle in t.lower() for t in row.tags)
            ]
        if date_from is not None or date_to is not None:
            rows = [
                row
                for row in rows
                if self._in_date_range(row.created_on, date_from, date_to)
            ]
        return rows

    @staticmethod
    def _evidence_counts(annotations: list[Annotation]) -> EvidenceCounts:
        emails = {
            annotation.email.strip().lower()
            for annotation in annotations
            if annotation.email and annotation.email.strip()
        }
        transcripts = {annotation.transcript_id for annotation in annotations}
        note_count = len(annotations)
        participant_count = len(emails) if emails else len(transcripts)
        basis = (
            "distinct annotation.email"
            if emails
            else "distinct transcriptId (no email on notes — weaker proxy)"
        )
        caution = (
            f"{note_count} note(s) from {participant_count} participant(s) "
            f"via {basis}. Do not say 'N of M participants' unless M is this "
            f"participant_count and every claim cites matching notes."
        )
        return EvidenceCounts(
            note_count=note_count,
            participant_count=participant_count,
            transcript_count=len(transcripts),
            participants_with_email=len(emails),
            caution=caution,
        )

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
                annotation.project_name or "",
                annotation.project_id or "",
                " ".join(annotation.tags),
                annotation.question_text or "",
                annotation.email or "",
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

    @staticmethod
    def _in_date_range(
        created_on: str | None,
        date_from: str | None,
        date_to: str | None,
    ) -> bool:
        if not created_on:
            return False
        value = _parse_date(created_on)
        if value is None:
            # Lexicographic fallback for ISO-ish strings
            if date_from and created_on < date_from:
                return False
            if date_to and created_on > date_to:
                return False
            return True
        if date_from:
            start = _parse_date(date_from)
            if start is not None and value < start:
                return False
        if date_to:
            end = _parse_date(date_to)
            if end is not None and value > end:
                return False
        return True


def _parse_date(raw: str) -> datetime | None:
    text = raw.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        try:
            value = datetime.fromisoformat(text[:10])
        except ValueError:
            return None
    # Compare as naive UTC-ish to allow date-only bounds like "2026-01-01"
    if value.tzinfo is not None:
        value = value.replace(tzinfo=None)
    return value
