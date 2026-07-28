"""Firestore read repository: loads Looppanel staging/production research data.

What: Provides query methods for annotations, projects, transcripts, summaries,
tags, and insights scoped by workspace or project.

How: Uses ``google.cloud.firestore`` with minimal normalization (timestamps, doc
id) and Pydantic aliases for camelCase fields. Annotations are scoped by
``projectId in (...)`` in 30-id chunks; ``workspace_id`` is derived from a
project cache because notes do not store it.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Protocol, TypeVar

from google.auth.exceptions import DefaultCredentialsError
from google.cloud import firestore

from loopanel_mcp.config import ANNOTATIONS_TABLE, DEFAULT_WORKSPACE_ID, GCP_PROJECT_ID
from loopanel_mcp.models import Annotation, Insight, Project, Summary, Tag, Transcript

_ADC_HINT = (
    "Firestore credentials missing. Run once: "
    "gcloud auth application-default login --no-launch-browser"
)

T = TypeVar("T")

# Firestore ``in`` queries accept at most 30 values per clause.
_IN_CHUNK = 30

_DATE_KEYS = frozenset({"createdOn", "updatedOn", "timestamp"})


def _iso_timestamp(value: Any) -> str | None:
    """Normalize Firestore timestamp values to ISO-8601 strings for Pydantic."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, datetime):
        text = value.isoformat()
        if value.tzinfo is None:
            return f"{text}Z"
        return text.replace("+00:00", "Z")
    if hasattr(value, "timestamp"):
        return (
            datetime.fromtimestamp(value.timestamp(), tz=timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )
    return str(value)


def _prepare_doc(doc_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Copy a Firestore document, set id, and ISO-format known date fields."""
    row: dict[str, Any] = dict(data)
    for key, value in row.items():
        if key in _DATE_KEYS or key.endswith("On"):
            row[key] = _iso_timestamp(value)
    row.setdefault("id", data.get("id") or doc_id)
    return row


def _parse(model: type[T], doc_id: str, data: dict[str, Any]) -> T:
    """Validate a Firestore document as a Pydantic model instance."""
    return model.model_validate(_prepare_doc(doc_id, data))


class FirestoreRepository:
    """Read-side Firestore client with workspace-scoped annotation queries."""

    def __init__(self, project_id: str = GCP_PROJECT_ID) -> None:
        """Initialize empty caches; Firestore client is created on first query."""
        self._project_id = project_id
        self._db: firestore.Client | None = None
        self._ready = False
        self._project_workspace: dict[str, str] = {}

    @property
    def _client(self) -> firestore.Client:
        """Return a Firestore client, creating it lazily on first access."""
        if self._db is None:
            try:
                self._db = firestore.Client(project=self._project_id)
            except DefaultCredentialsError as exc:
                raise RuntimeError(_ADC_HINT) from exc
        return self._db

    def ensure_ready(self) -> None:
        """Warm the project→workspace map for annotation workspace backfill."""
        if self._ready:
            return
        for snap in self._client.collection("projects").stream():
            data = snap.to_dict() or {}
            pid = str(data.get("id") or snap.id)
            ws = data.get("workspace_id")
            if ws:
                self._project_workspace[pid] = str(ws)
        self._ready = True

    def list_all(self, workspace_id: str | None = None) -> list[Annotation]:
        """Return all annotations for a workspace via chunked ``projectId`` queries."""
        self.ensure_ready()
        ws = workspace_id or DEFAULT_WORKSPACE_ID
        project_ids = self._project_ids_for_workspace(ws)
        if not project_ids:
            return []

        rows: list[Annotation] = []
        for chunk in _chunks(project_ids, _IN_CHUNK):
            rows.extend(self._query_annotations("projectId", chunk, operator="in"))
        return self._dedupe_annotations(rows)

    def list_by_transcript(self, transcript_id: str) -> list[Annotation]:
        """Return annotations for one transcript sorted by start timestamp."""
        self.ensure_ready()
        rows = self._query_annotations("transcriptId", transcript_id)
        return sorted(rows, key=lambda item: item.start_ms)

    def list_projects(self, workspace_id: str | None = None) -> list[Project]:
        """Return projects, optionally filtered by workspace, sorted by created date."""
        self.ensure_ready()
        query = self._client.collection("projects")
        if workspace_id is not None:
            query = query.where("workspace_id", "==", workspace_id)
        rows = [_parse(Project, snap.id, snap.to_dict() or {}) for snap in query.stream()]
        return sorted(rows, key=lambda p: p.created_on or "")

    def get_project(self, project_id: str) -> Project | None:
        """Look up a project by Firestore document id."""
        self.ensure_ready()
        snap = self._client.collection("projects").document(project_id).get()
        if not snap.exists:
            return None
        return _parse(Project, snap.id, snap.to_dict() or {})

    def list_transcripts(
        self,
        *,
        workspace_id: str | None = None,
        project_id: str | None = None,
    ) -> list[Transcript]:
        """Return transcripts filtered by workspace and/or project."""
        self.ensure_ready()
        query: firestore.Query = self._client.collection("transcripts")
        if workspace_id is not None:
            query = query.where("workspace_id", "==", workspace_id)
        if project_id is not None:
            query = query.where("projectId", "==", project_id)
        rows = [_parse(Transcript, snap.id, snap.to_dict() or {}) for snap in query.stream()]
        return sorted(rows, key=lambda t: t.created_on or "")

    def get_transcript(self, transcript_id: str) -> Transcript | None:
        """Look up a transcript by Firestore document id."""
        self.ensure_ready()
        snap = self._client.collection("transcripts").document(transcript_id).get()
        if not snap.exists:
            return None
        return _parse(Transcript, snap.id, snap.to_dict() or {})

    def get_summary(self, transcript_id: str) -> Summary | None:
        """Return the first session summary linked to a transcript id."""
        self.ensure_ready()
        docs = list(
            self._client.collection("summaries")
            .where("transcript_id", "==", transcript_id)
            .limit(1)
            .stream()
        )
        if not docs:
            return None
        snap = docs[0]
        return _parse(Summary, snap.id, snap.to_dict() or {})

    def list_summaries(self, *, project_id: str | None = None) -> list[Summary]:
        """Return summaries, optionally filtered by project id."""
        self.ensure_ready()
        query: firestore.Query = self._client.collection("summaries")
        if project_id is not None:
            query = query.where("project_id", "==", project_id)
        return [_parse(Summary, snap.id, snap.to_dict() or {}) for snap in query.stream()]

    def list_tags(self, workspace_id: str | None = None) -> list[Tag]:
        """Return workspace tags used for annotation filtering."""
        self.ensure_ready()
        query: firestore.Query = self._client.collection("tags")
        if workspace_id is not None:
            query = query.where("workspace_id", "==", workspace_id)
        return [_parse(Tag, snap.id, snap.to_dict() or {}) for snap in query.stream()]

    def list_insights(self, project_id: str | None = None) -> list[Insight]:
        """Return project insights for the workspace."""
        self.ensure_ready()
        query: firestore.Query = self._client.collection("insights")
        if project_id is not None:
            query = query.where("projectId", "==", project_id)
        return [_parse(Insight, snap.id, snap.to_dict() or {}) for snap in query.stream()]

    def _project_ids_for_workspace(self, workspace_id: str) -> list[str]:
        """Collect project ids belonging to a workspace."""
        return [project.id for project in self.list_projects(workspace_id)]

    def _query_annotations(
        self,
        field: str,
        value: str | list[str],
        *,
        operator: str = "==",
    ) -> list[Annotation]:
        """Run a Firestore query on the annotations collection."""
        collection = self._client.collection(ANNOTATIONS_TABLE)
        if operator == "in":
            query = collection.where(field, "in", value)
        else:
            query = collection.where(field, operator, value)

        rows: list[Annotation] = []
        for snap in query.stream():
            prepared = _prepare_doc(snap.id, snap.to_dict() or {})
            if "workspace_id" not in prepared:
                pid = str(prepared.get("projectId") or "")
                prepared["workspace_id"] = self._project_workspace.get(pid, "")
            rows.append(Annotation.model_validate(prepared))
        return rows

    @staticmethod
    def _dedupe_annotations(rows: list[Annotation]) -> list[Annotation]:
        """Remove duplicate annotations when merging chunked projectId queries."""
        seen: set[str] = set()
        unique: list[Annotation] = []
        for row in rows:
            if row.id in seen:
                continue
            seen.add(row.id)
            unique.append(row)
        return unique


def _chunks(items: list[str], size: int) -> list[list[str]]:
    """Split a list into fixed-size slices for Firestore ``in`` query limits."""
    return [items[i : i + size] for i in range(0, len(items), size)]


_default_repo: FirestoreRepository | None = None


class AnnotationRepository(Protocol):
    """Structural interface shared by ``FirestoreRepository`` and test doubles."""

    def ensure_ready(self) -> None: ...

    def list_all(self, workspace_id: str | None = None) -> list[Annotation]: ...

    def list_by_transcript(self, transcript_id: str) -> list[Annotation]: ...

    def list_projects(self, workspace_id: str | None = None) -> list[Project]: ...

    def get_project(self, project_id: str) -> Project | None: ...

    def list_transcripts(
        self,
        *,
        workspace_id: str | None = None,
        project_id: str | None = None,
    ) -> list[Transcript]: ...

    def get_transcript(self, transcript_id: str) -> Transcript | None: ...

    def get_summary(self, transcript_id: str) -> Summary | None: ...

    def list_summaries(self, *, project_id: str | None = None) -> list[Summary]: ...

    def list_tags(self, workspace_id: str | None = None) -> list[Tag]: ...

    def list_insights(self, project_id: str | None = None) -> list[Insight]: ...


def get_repository() -> FirestoreRepository:
    """Return the process-wide Firestore repository singleton."""
    global _default_repo
    if _default_repo is None:
        _default_repo = FirestoreRepository()
    return _default_repo
