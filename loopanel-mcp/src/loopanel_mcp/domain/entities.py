from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Project(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str
    name: str
    workspace_id: str
    created_on: str | None = Field(default=None, alias="createdOn")
    updated_on: str | None = Field(default=None, alias="updatedOn")
    session_count: int = Field(default=0, alias="sessionCount")
    emoji: str | None = None
    user_id: str | None = Field(default=None, alias="userId")


class Transcript(BaseModel):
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
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    text: str
    workspace_id: str
    project_id: str | None = Field(default=None, alias="projectId")
    user_id: str | None = Field(default=None, alias="userId")
    created_on: str | None = Field(default=None, alias="createdOn")
    updated_on: str | None = Field(default=None, alias="updatedOn")


class ProjectCard(BaseModel):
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
    transcript: Transcript
    project_name: str | None = None
    summary_short: str | None = None
    summary: str | None = None
    annotation_count: int = 0
    annotations: list[Any] = Field(default_factory=list)
