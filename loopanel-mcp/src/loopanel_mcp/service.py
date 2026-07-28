"""Business logic: search, themes, sentiment, and workspace summaries over Firestore.

What: ``ResearchService`` is the core read layer between MCP tools and the
repository — it filters, searches, clusters themes, and computes honest counts.

How: Delegates persistence to ``AnnotationRepository`` (Firestore in production),
applies in-memory filters for tags/dates, and uses keyword scoring from
``THEME_CATALOG`` for theme synthesis.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime

from loopanel_mcp.config import (
    DEFAULT_PROJECT_ID,
    DEFAULT_QUOTE_LIMIT,
    DEFAULT_WORKSPACE_ID,
)
from loopanel_mcp.firestore_repository import AnnotationRepository, get_repository
from loopanel_mcp.formatters import to_citation
from loopanel_mcp.models import (
    OTHER_THEME,
    THEME_CATALOG,
    Annotation,
    EvidenceCounts,
    CompareOption,
    CompareOptionsResult,
    ProjectCard,
    Sentiment,
    SentimentBreakdownResult,
    SentimentCounts,
    ThemeCluster,
    ThemeClusterView,
    ThemeDefinition,
    ThemesResult,
    Transcript,
    TranscriptDetail,
    WorkspaceSummary,
    score_text,
)
from loopanel_mcp.search import search_score


class ResearchService:
    """Read-side research operations over the Looppanel Firestore workspace."""

    def __init__(self, repo: AnnotationRepository | None = None) -> None:
        """Create the service; inject ``repo`` in tests, else use Firestore singleton."""
        self._repo = repo or get_repository()

    def ensure_ready(self) -> None:
        """Warm repository caches (project→workspace map) before tool calls."""
        self._repo.ensure_ready()

    def evidence_counts(self, annotations: list[Annotation]) -> EvidenceCounts:
        """Public wrapper for participant/note denominators on a quote set."""
        return self._evidence_counts(annotations)

    def workspace_summary(self, workspace_id: str | None = None) -> WorkspaceSummary:
        """Aggregate counts, sentiment, tags, and study names for one workspace.

        How: Loads all annotations, projects, transcripts, and tags for the
        resolved workspace id, computes sentiment and evidence counts, and returns
        a ``WorkspaceSummary`` with project names and transcript ids.
        """
        ws = self._workspace_id(workspace_id)
        rows = self._repo.list_all(ws)
        projects = self._repo.list_projects(ws)
        transcripts = self._repo.list_transcripts(workspace_id=ws)
        tags = self._repo.list_tags(ws)
        counts = self._sentiment_counts(rows)
        evidence = self._evidence_counts(rows)
        return WorkspaceSummary(
            workspace_id=ws or DEFAULT_WORKSPACE_ID,
            annotation_count=len(rows),
            participant_count=evidence.participant_count,
            project_count=len(projects),
            transcript_count=len(transcripts),
            projects=[project.name for project in projects],
            transcripts=sorted({row.id for row in transcripts} | {row.transcript_id for row in rows}),
            sentiment=counts,
            themes_available=[
                theme.title for theme in self._theme_catalog(ws)
            ],
            tags_available=sorted({tag.name for tag in tags}),
            evidence=evidence,
        )

    def list_studies(self, workspace_id: str | None = None) -> list[ProjectCard]:
        """Build enriched study cards with highlights and note counts.

        How: For each project, counts matching annotations/transcripts, pulls up
        to three summary shorts and the first insight, and returns ``ProjectCard``
        rows sorted by Firestore created date.
        """
        ws = self._workspace_id(workspace_id)
        projects = self._repo.list_projects(ws)
        project_ids = {project.id for project in projects}
        annotations = self._repo.list_all(ws)
        transcripts = self._repo.list_transcripts(workspace_id=ws)
        summaries = [
            summary
            for summary in self._repo.list_summaries()
            if summary.project_id in project_ids
        ]
        insights = [
            insight
            for insight in self._repo.list_insights()
            if insight.project_id in project_ids
        ]

        ann_by_project: dict[str, list[Annotation]] = defaultdict(list)
        for annotation in annotations:
            if annotation.project_id:
                ann_by_project[annotation.project_id].append(annotation)

        transcript_counts: dict[str, int] = defaultdict(int)
        for transcript in transcripts:
            transcript_counts[transcript.project_id] += 1

        summary_by_project: dict[str, list[str]] = defaultdict(list)
        for summary in summaries:
            if len(summary_by_project[summary.project_id]) < 3:
                summary_by_project[summary.project_id].append(summary.summary_short)

        insight_by_project: dict[str, str] = {}
        for insight in insights:
            if insight.project_id and insight.project_id not in insight_by_project:
                insight_by_project[insight.project_id] = insight.text

        return [
            ProjectCard(
                id=project.id,
                name=project.name,
                emoji=project.emoji,
                created_on=project.created_on,
                session_count=project.session_count,
                transcript_count=transcript_counts[project.id],
                annotation_count=len(ann_by_project[project.id]),
                summary_highlights=summary_by_project[project.id],
                insight=insight_by_project.get(project.id),
            )
            for project in projects
        ]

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
        """Keyword and fuzzy search over annotations with optional filters.

        How: Builds a filtered pool via ``_filter_pool``, scores each annotation
        with ``search_score`` (exact, token, and fuzzy matches), and returns hits
        sorted by relevance.
        """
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

        scored: list[tuple[float, Annotation]] = []
        seen: set[str] = set()
        for annotation in pool:
            if annotation.id in seen:
                continue
            score = search_score(annotation, needle)
            if score > 0:
                scored.append((score, annotation))
                seen.add(annotation.id)
        scored.sort(key=lambda item: (-item[0], item[1].start_ms))
        return [annotation for _, annotation in scored]

    def find_evidence(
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
        """Filter annotations by query, sentiment, transcript, tag, and dates.

        How: Uses ``search`` when ``query`` is set, else ``_filter_pool``; then
        applies sentiment and transcript filters and truncates to ``limit``.
        """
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
        """Return session metadata, summary, and all annotations for a transcript.

        How: Loads transcript and annotations from the repo; if the transcript
        doc is missing but annotations exist, synthesizes minimal ``Transcript``
        metadata from the first annotation. Joins project name and summary.
        """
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
        """Count sentiment labels for a filtered slice of annotations.

        How: Optionally keyword-filters via ``search``, else uses ``_filter_pool``,
        then tallies positive/negative/neutral and attaches evidence counts.
        """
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

    def compare_options(
        self,
        question: str,
        workspace_id: str | None = None,
        *,
        project_id: str | None = None,
        tag: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        quotes_per_option: int = 3,
    ) -> CompareOptionsResult:
        """Rank options in a comparison question using note and sentiment evidence."""
        options = _extract_options(question)
        if len(options) < 2:
            options = _infer_options(question, self.list_studies())

        ranked_options: list[CompareOption] = []
        all_rows: list[Annotation] = []

        for label in options:
            rows = self.search(
                label,
                workspace_id,
                project_id=project_id,
                tag=tag,
                date_from=date_from,
                date_to=date_to,
            )
            all_rows.extend(rows)
            counts = self._sentiment_counts(rows)
            evidence = self._evidence_counts(rows)
            negatives = [row for row in rows if row.data is Sentiment.NEGATIVE]
            positives = [row for row in rows if row.data is Sentiment.POSITIVE]
            sample = (negatives + positives + rows)[:quotes_per_option]
            ranked_options.append(
                CompareOption(
                    label=label,
                    note_count=evidence.note_count,
                    participant_count=evidence.participant_count,
                    negative_count=counts.negative,
                    positive_count=counts.positive,
                    neutral_count=counts.neutral,
                    signal=_signal_strength(evidence.note_count, evidence.participant_count),
                    top_quotes=[to_citation(item) for item in sample],
                )
            )

        ranked_options.sort(
            key=lambda item: (item.negative_count, item.note_count, item.participant_count),
            reverse=True,
        )
        for index, option in enumerate(ranked_options, start=1):
            option.rank = index

        return CompareOptionsResult(
            question=question,
            options=ranked_options,
            evidence=self._evidence_counts(all_rows) if all_rows else None,
        )

    def themes_result(
        self,
        workspace_id: str | None = None,
        *,
        project_id: str | None = None,
        tag: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> ThemesResult:
        """Cluster annotations into themes and return serializable citations."""
        pool = self._filter_pool(
            workspace_id=workspace_id,
            project_id=project_id,
            tag=tag,
            date_from=date_from,
            date_to=date_to,
        )
        clusters = self._theme_clusters(pool, workspace_id)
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
            evidence=self._evidence_counts(pool),
        )

    def _theme_clusters(
        self,
        pool: list[Annotation],
        workspace_id: str | None,
    ) -> list[ThemeCluster]:
        """Cluster a filtered annotation pool into workspace tags or keyword themes."""
        catalog = self._theme_catalog(self._workspace_id(workspace_id))
        used: set[str] = set()
        clusters: list[ThemeCluster] = []

        for definition in catalog:
            quotes = self._quotes_for_theme(definition, pool, used)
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

    def _quotes_for_theme(
        self,
        definition: ThemeDefinition,
        pool: list[Annotation],
        used: set[str],
    ) -> list[Annotation]:
        """Assign unused annotations to a theme via tag match or keyword score."""
        tag_keyword = definition.keywords[0].lower() if definition.keywords else ""
        matched: list[Annotation] = []
        for annotation in pool:
            if annotation.id in used:
                continue
            if tag_keyword and any(
                tag_keyword == tag.lower() or tag_keyword in tag.lower()
                for tag in annotation.tags
            ):
                matched.append(annotation)
                continue
            if score_text(annotation.text, definition.keywords) > 0:
                matched.append(annotation)
        return matched

    def _theme_catalog(self, workspace_id: str | None) -> tuple[ThemeDefinition, ...]:
        """Build theme definitions from workspace tags, falling back to the static catalog."""
        ws = self._workspace_id(workspace_id)
        tags = self._repo.list_tags(ws)
        if tags:
            ranked = sorted(tags, key=lambda tag: tag.tagged_note_count, reverse=True)
            return tuple(
                ThemeDefinition(
                    id=tag.id,
                    title=tag.name.replace("-", " ").title(),
                    summary=tag.description or f"Notes tagged “{tag.name}”.",
                    keywords=(tag.name.lower(),),
                )
                for tag in ranked
                if tag.name
            )
        return THEME_CATALOG

    def _filter_pool(
        self,
        *,
        workspace_id: str | None = None,
        project_id: str | None = None,
        tag: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[Annotation]:
        """Apply workspace, project, tag, and date filters to all annotations.

        How: Resolves default workspace/project ids, loads ``list_all``, then
        progressively narrows the list with project id, case-insensitive tag
        substring match, and ``_in_date_range`` on ``created_on``.
        """
        ws = self._workspace_id(workspace_id)
        pid = self._project_id(project_id)
        rows = self._repo.list_all(ws)
        if pid is not None:
            rows = [row for row in rows if row.project_id == pid]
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
    def _workspace_id(workspace_id: str | None) -> str | None:
        """Default to ``DEFAULT_WORKSPACE_ID`` when the caller omits workspace_id."""
        if workspace_id is not None:
            return workspace_id
        return DEFAULT_WORKSPACE_ID

    @staticmethod
    def _project_id(project_id: str | None) -> str | None:
        """Apply ``DEFAULT_PROJECT_ID`` from environment when project_id is omitted."""
        return project_id or DEFAULT_PROJECT_ID

    @staticmethod
    def _evidence_counts(annotations: list[Annotation]) -> EvidenceCounts:
        """Derive participant count from emails, falling back to transcript ids.

        How: Counts distinct lowercased ``annotation.email`` when any exist;
        otherwise uses distinct ``transcript_id`` as a weaker proxy. Builds a
        caution string telling the model not to invent "N of M participants".
        """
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
        """Tally positive, negative, and neutral labels across annotations."""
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
    def _in_date_range(
        created_on: str | None,
        date_from: str | None,
        date_to: str | None,
    ) -> bool:
        """Check whether an annotation's ``createdOn`` falls in the inclusive range.

        How: Parses ISO dates via ``_parse_date`` when possible; falls back to
        lexicographic string comparison for malformed timestamps.
        """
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


def _signal_strength(note_count: int, participant_count: int) -> str:
    """Label evidence strength for prioritization rankings."""
    if note_count >= 8 and participant_count >= 4:
        return "strong"
    if note_count >= 4 and participant_count >= 2:
        return "moderate"
    if note_count >= 1:
        return "weak"
    return "none"


def _extract_options(question: str) -> list[str]:
    """Split a prioritization question into comparable options."""
    text = question.strip().rstrip("?")
    text = re.sub(
        r"^(should we prioritize|should we fix|should we build|should we|prioritize)\s+",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()
    for sep in (" versus ", " vs. ", " vs ", " or "):
        if sep in text.lower():
            parts = re.split(re.escape(sep), text, flags=re.IGNORECASE)
            return [part.strip(" ?.") for part in parts if part.strip(" ?.")]
    return []


def _infer_options(question: str, projects: list[ProjectCard]) -> list[str]:
    """Guess comparison options from study names when the question lacks 'A or B'."""
    lowered = question.lower()
    hits = [project.name for project in projects if project.name.lower() in lowered]
    if len(hits) >= 2:
        return hits[:4]
    keywords = re.findall(r"[a-z]{4,}", lowered)
    options: list[str] = []
    for keyword in keywords:
        if keyword in {"should", "prioritize", "research", "improve", "fix", "build"}:
            continue
        if keyword not in options:
            options.append(keyword)
        if len(options) >= 4:
            break
    return options


def _parse_date(raw: str) -> datetime | None:
    """Parse ISO date/datetime strings for filter comparisons.

    How: Strips whitespace, converts trailing ``Z`` to ``+00:00``, tries full
    ``fromisoformat`` then date-only prefix; returns naive datetime for comparison.
    """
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
