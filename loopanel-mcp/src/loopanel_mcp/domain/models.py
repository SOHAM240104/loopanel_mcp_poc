from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Sentiment(StrEnum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


class Annotation(BaseModel):
    """Loopanel-shaped sentiment annotation.

    ``workspace_id`` is joined from ``projects`` for local filtering — not a
    prod annotations column.
    """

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
    user_id: str = Field(alias="userId")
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
        return Sentiment(str(value).lower())

    def to_storage(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": self.id,
            "type": self.type,
            "data": self.data.value,
            "color": self.color,
            "text": self.text,
            "from": self.start_ms,
            "to": self.end_ms,
            "fileName": self.file_name,
            "transcriptId": self.transcript_id,
            "userId": self.user_id,
            "workspace_id": self.workspace_id,
            "tags": list(self.tags),
        }
        optional = {
            "createdOn": self.created_on,
            "updatedOn": self.updated_on,
            "projectId": self.project_id,
            "projectName": self.project_name,
            "questionId": self.question_id,
            "questionText": self.question_text,
            "email": self.email,
        }
        for key, value in optional.items():
            if value is not None:
                payload[key] = value
        return payload


class Citation(BaseModel):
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
    id: str
    title: str
    summary: str
    keywords: tuple[str, ...]


class ThemeCluster(BaseModel):
    id: str
    title: str
    summary: str
    sentiment: Sentiment
    quotes: list[Annotation]


class SentimentCounts(BaseModel):
    positive: int = 0
    negative: int = 0
    neutral: int = 0

    def dominant(self) -> Sentiment:
        ranking = [
            (Sentiment.NEGATIVE, self.negative),
            (Sentiment.POSITIVE, self.positive),
            (Sentiment.NEUTRAL, self.neutral),
        ]
        ranking.sort(key=lambda item: item[1], reverse=True)
        return ranking[0][0]


class EvidenceCounts(BaseModel):
    """Honest denominators: notes ≠ participants."""

    note_count: int
    participant_count: int
    transcript_count: int
    participants_with_email: int
    caution: str


class SentimentBreakdownResult(BaseModel):
    total: int
    sentiment: SentimentCounts
    evidence: EvidenceCounts | None = None


class WorkspaceSummary(BaseModel):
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
    id: str
    title: str
    summary: str
    sentiment: Sentiment
    quote_count: int
    quotes: list[Citation]


class ThemesResult(BaseModel):
    theme_count: int
    themes: list[ThemeClusterView]
