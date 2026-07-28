"""Domain models, theme catalog, and API result schemas for Looppanel research data.

What: Pydantic models mirror Firestore collections (annotations, projects,
transcripts) plus derived types for MCP tool responses.

How: Models use ``populate_by_name`` to accept both snake_case Python fields and
camelCase Firestore aliases. ``THEME_CATALOG`` drives keyword-based theme
clustering in ``ResearchService.themes_result``.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Sentiment(StrEnum):
    """Annotation sentiment label stored in Firestore ``data`` field."""

    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


class Annotation(BaseModel):
    """Loopanel annotation (research note/quote) from Firestore."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str
    type: str = "sentiment"
    data: Sentiment
    color: str
    text: str
    start_ms: int = Field(alias="from")
    end_ms: int = Field(alias="to")
    file_name: str = Field(alias="fileName")
    transcript_id: str = Field(alias="transcriptId")
    user_id: str = Field(default="", alias="userId")
    workspace_id: str
    tags: list[str] = Field(default_factory=list)
    created_on: str | None = Field(default=None, alias="createdOn")
    updated_on: str | None = Field(default=None, alias="updatedOn")
    project_id: str | None = Field(default=None, alias="projectId")
    project_name: str | None = Field(default=None, alias="projectName")
    question_id: str | None = Field(default=None, alias="questionId")
    question_text: str | None = Field(default=None, alias="questionText")
    email: str | None = None

    @field_validator("data", mode="before")
    @classmethod
    def _coerce_sentiment(cls, value: Any) -> Sentiment:
        """Coerce Firestore string values to ``Sentiment`` enum (case-insensitive)."""
        return Sentiment(str(value).lower())

    @field_validator("tags", mode="before")
    @classmethod
    def _coerce_tags(cls, value: Any) -> list[str]:
        """Accept tag names as strings or Firestore tag objects with a ``name`` field."""
        if not value:
            return []
        tags: list[str] = []
        for item in value:
            if isinstance(item, str):
                tags.append(item)
            elif isinstance(item, dict):
                name = item.get("name")
                if name:
                    tags.append(str(name))
            else:
                tags.append(str(item))
        return tags


class Citation(BaseModel):
    """Chat-facing quote with display timestamps and study metadata."""

    id: str
    quote: str
    sentiment: Sentiment
    color: str
    timestamp: str
    timestamp_range: str
    start_ms: int
    end_ms: int
    video: str
    transcript_id: str
    workspace_id: str
    type: str
    project_id: str | None = None
    project_name: str | None = None
    tags: list[str] = Field(default_factory=list)
    email: str | None = None
    question_text: str | None = None


class ThemeDefinition(BaseModel):
    """Keyword-based theme used for clustering and search expansion."""

    id: str
    title: str
    summary: str
    keywords: tuple[str, ...]


class ThemeCluster(BaseModel):
    """Internal theme bucket holding raw ``Annotation`` quotes before formatting."""

    id: str
    title: str
    summary: str
    sentiment: Sentiment
    quotes: list[Annotation]


class SentimentCounts(BaseModel):
    """Aggregate positive / negative / neutral note counts."""

    positive: int = 0
    negative: int = 0
    neutral: int = 0

    def dominant(self) -> Sentiment:
        """Return the sentiment with the highest count; ties favor negative.

        How: Sorts (sentiment, count) pairs descending and returns the top label.
        """
        ranking = [
            (Sentiment.NEGATIVE, self.negative),
            (Sentiment.POSITIVE, self.positive),
            (Sentiment.NEUTRAL, self.neutral),
        ]
        ranking.sort(key=lambda item: item[1], reverse=True)
        return ranking[0][0]


class EvidenceCounts(BaseModel):
    """Honest denominators separating note count from participant count."""

    note_count: int
    participant_count: int
    transcript_count: int
    participants_with_email: int
    caution: str


class SentimentBreakdownResult(BaseModel):
    """Sentiment breakdown for ``themes_and_sentiment``."""

    total: int
    sentiment: SentimentCounts
    evidence: EvidenceCounts | None = None


class WorkspaceSummary(BaseModel):
    """High-level workspace stats returned by ``list_workspace``."""

    workspace_id: str
    annotation_count: int
    participant_count: int = 0
    project_count: int = 0
    transcript_count: int = 0
    projects: list[str] = Field(default_factory=list)
    transcripts: list[str]
    sentiment: SentimentCounts
    themes_available: list[str]
    tags_available: list[str] = Field(default_factory=list)
    evidence: EvidenceCounts | None = None
    count_caution: str = (
        "Counts are notes/annotations unless labeled as participants "
        "(distinct annotation.email)."
    )


class ThemeClusterView(BaseModel):
    """Serializable theme cluster with ``Citation`` objects for MCP JSON responses."""

    id: str
    title: str
    summary: str
    sentiment: Sentiment
    quote_count: int
    quotes: list[Citation]


class ThemesResult(BaseModel):
    """Theme clusters returned by ``themes_and_sentiment``."""

    theme_count: int
    themes: list[ThemeClusterView]
    evidence: EvidenceCounts | None = None


class CompareOption(BaseModel):
    """Evidence snapshot for one side of a compare-options question."""

    label: str
    rank: int = 0
    note_count: int = 0
    participant_count: int = 0
    negative_count: int = 0
    positive_count: int = 0
    neutral_count: int = 0
    signal: str = "weak"
    top_quotes: list[Citation] = Field(default_factory=list)


class CompareOptionsResult(BaseModel):
    """Ranked research-backed options for a compare-options question."""

    question: str
    options: list[CompareOption]
    evidence: EvidenceCounts | None = None
    uncertainty: str = (
        "Rankings use note frequency and negative sentiment only — not severity "
        "or revenue impact. Treat as research-backed guidance, not certainty."
    )


class Project(BaseModel):
    """Firestore ``projects`` collection document (a research study)."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str
    name: str
    workspace_id: str = ""
    created_on: str | None = Field(default=None, alias="createdOn")
    updated_on: str | None = Field(default=None, alias="updatedOn")
    session_count: int = Field(default=0, alias="sessionCount")
    emoji: str | None = None
    user_id: str | None = Field(default=None, alias="userId")


class Transcript(BaseModel):
    """Firestore ``transcripts`` document (one interview session)."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str
    file_name: str = Field(alias="fileName")
    project_id: str = Field(alias="projectId")
    workspace_id: str
    user_name: str | None = Field(default=None, alias="userName")
    speaker_list: list[str] = Field(default_factory=list)
    created_on: str | None = Field(default=None, alias="createdOn")
    updated_on: str | None = Field(default=None, alias="updatedOn")
    note_count: int = Field(default=0, alias="noteCount")
    tag_count: int = Field(default=0, alias="tagCount")
    source: str | None = None
    user_id: str | None = Field(default=None, alias="userId")


class Summary(BaseModel):
    """Session-level AI summary linked to a transcript."""

    model_config = ConfigDict(extra="ignore")

    transcript_id: str
    project_id: str
    project_name: str
    filename: str | None = None
    summarization_level: str | None = None
    summary_short: str
    summary: str
    timestamp: str | None = None


class Tag(BaseModel):
    """Workspace or project tag applied to annotations."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str
    name: str
    description: str | None = None
    color: str | None = None
    type: str | None = None
    project_id: str | None = Field(default=None, alias="projectId")
    workspace_id: str
    tagged_note_count: int = Field(default=0, alias="taggedNoteCount")


class Insight(BaseModel):
    """Project-level insight text from Firestore ``insights`` collection."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    text: str
    workspace_id: str
    project_id: str | None = Field(default=None, alias="projectId")
    user_id: str | None = Field(default=None, alias="userId")
    created_on: str | None = Field(default=None, alias="createdOn")
    updated_on: str | None = Field(default=None, alias="updatedOn")


class ProjectCard(BaseModel):
    """Enriched study row for ``list_studies`` markdown output."""

    id: str
    name: str
    emoji: str | None = None
    created_on: str | None = None
    session_count: int = 0
    transcript_count: int = 0
    annotation_count: int = 0
    summary_highlights: list[str] = Field(default_factory=list)
    insight: str | None = None


class TranscriptDetail(BaseModel):
    """Full transcript view: metadata, summary, and annotation list."""

    transcript: Transcript
    project_name: str | None = None
    summary_short: str | None = None
    summary: str | None = None
    annotation_count: int = 0
    annotations: list[Annotation] = Field(default_factory=list)


# Predefined themes for keyword clustering (not ML-generated).
THEME_CATALOG: tuple[ThemeDefinition, ...] = (
    ThemeDefinition(
        id="peer-feedback",
        title="Peer feedback bias",
        summary=(
            "Reviews feel unfair when reviewers lack shared history "
            "or give vague guidance."
        ),
        keywords=(
            "bias",
            "peer",
            "review",
            "trainee",
            "feedback",
            "vague",
            "proactive",
            "paired",
            "coach",
        ),
    ),
    ThemeDefinition(
        id="onboarding",
        title="Onboarding friction",
        summary=(
            "Too many steps without progress cues; users want clarity "
            "on how far they are."
        ),
        keywords=("onboarding", "steps", "progress", "screens", "welcome", "tour"),
    ),
    ThemeDefinition(
        id="navigation",
        title="Navigation & settings",
        summary="Key preferences are hard to find; discovery relies on teammates.",
        keywords=("settings", "preferences", "buried", "notifications", "mute"),
    ),
    ThemeDefinition(
        id="trust-checkout",
        title="Trust & checkout",
        summary=(
            "Money flows and error states feel risky without plain-language "
            "reassurance."
        ),
        keywords=("transfer", "checkout", "error", "trustworthy", "retry", "support"),
    ),
    ThemeDefinition(
        id="what-works",
        title="What works",
        summary=(
            "Biometrics, clips, search, and coached feedback create delight "
            "and speed."
        ),
        keywords=(
            "biometric",
            "clip",
            "search",
            "highlight",
            "examples",
            "coach",
            "progress bar",
        ),
    ),
    ThemeDefinition(
        id="research-context",
        title="Research context",
        summary="Study setup, cadence, and participant mix for this round.",
        keywords=("quarter", "interviewed", "participants", "mid-level", "form", "sync"),
    ),
)

OTHER_THEME = ThemeDefinition(
    id="other",
    title="Other signals",
    summary="Additional quotes that did not strongly match a primary theme.",
    keywords=(),
)


def score_text(text: str, keywords: tuple[str, ...]) -> int:
    """Count how many theme keywords appear in ``text`` (case-insensitive).

    How: Lowercases the quote and checks substring presence for each keyword;
    used to rank annotations into theme clusters.
    """
    lowered = text.lower()
    return sum(1 for keyword in keywords if keyword.lower() in lowered)
