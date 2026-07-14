from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Sentiment(StrEnum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


class Annotation(BaseModel):
    """Firestore-shaped sentiment annotation document."""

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

    @field_validator("data", mode="before")
    @classmethod
    def _coerce_sentiment(cls, value: Any) -> Sentiment:
        return Sentiment(str(value).lower())

    def to_storage(self) -> dict[str, Any]:
        """Serialize using the on-disk / Firestore field names."""
        return {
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
        }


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


class WorkspaceSummary(BaseModel):
    workspace_id: str
    annotation_count: int
    transcripts: list[str]
    sentiment: SentimentCounts
    themes_available: list[str]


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


class SentimentBreakdownResult(BaseModel):
    total: int
    sentiment: SentimentCounts
