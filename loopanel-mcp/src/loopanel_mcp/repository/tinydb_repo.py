from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from tinydb import Query, TinyDB

from loopanel_mcp.config import (
    ANNOTATIONS_TABLE,
    DB_PATH,
    DEFAULT_WORKSPACE_ID,
    WORKSPACE_SEED_PATH,
)
from loopanel_mcp.domain.entities import Insight, Project, Summary, Tag, Transcript
from loopanel_mcp.domain.models import Annotation

TABLES = (
    "projects",
    "tags",
    "transcripts",
    "summaries",
    "insights",
    ANNOTATIONS_TABLE,
)


class TinyDBAnnotationRepository:
    """Multi-table TinyDB store seeded from workspace JSON."""

    def __init__(
        self,
        db_path: Path = DB_PATH,
        seed_path: Path = WORKSPACE_SEED_PATH,
        table_name: str = ANNOTATIONS_TABLE,
    ) -> None:
        self._db_path = db_path
        self._seed_path = seed_path
        self._table_name = table_name
        self._lock = threading.Lock()
        self._ready = False

    def ensure_ready(self) -> None:
        with self._lock:
            if self._ready and self._db_path.exists():
                return
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            db = TinyDB(self._db_path)
            try:
                if self._needs_seed(db):
                    self._insert_workspace_seed(db)
            finally:
                db.close()
            self._ready = True

    def list_all(self, workspace_id: str | None = None) -> list[Annotation]:
        self.ensure_ready()
        rows = self._read_annotations()
        if workspace_id is None:
            return rows
        return [row for row in rows if row.workspace_id == workspace_id]

    def list_by_transcript(self, transcript_id: str) -> list[Annotation]:
        self.ensure_ready()
        db = TinyDB(self._db_path)
        try:
            table = db.table(self._table_name)
            Ann = Query()
            raw = table.search(Ann.transcriptId == transcript_id)
        finally:
            db.close()
        annotations = [Annotation.model_validate(item) for item in raw]
        return sorted(annotations, key=lambda item: item.start_ms)

    def list_projects(self, workspace_id: str | None = None) -> list[Project]:
        self.ensure_ready()
        rows = [Project.model_validate(item) for item in self._table_all("projects")]
        if workspace_id is None:
            return sorted(rows, key=lambda p: p.created_on or "")
        return sorted(
            [row for row in rows if row.workspace_id == workspace_id],
            key=lambda p: p.created_on or "",
        )

    def get_project(self, project_id: str) -> Project | None:
        self.ensure_ready()
        for item in self._table_all("projects"):
            if item.get("id") == project_id:
                return Project.model_validate(item)
        return None

    def list_transcripts(
        self,
        *,
        workspace_id: str | None = None,
        project_id: str | None = None,
    ) -> list[Transcript]:
        self.ensure_ready()
        rows = [Transcript.model_validate(item) for item in self._table_all("transcripts")]
        if workspace_id is not None:
            rows = [row for row in rows if row.workspace_id == workspace_id]
        if project_id is not None:
            rows = [row for row in rows if row.project_id == project_id]
        return sorted(rows, key=lambda t: t.created_on or "")

    def get_transcript(self, transcript_id: str) -> Transcript | None:
        self.ensure_ready()
        for item in self._table_all("transcripts"):
            if item.get("id") == transcript_id:
                return Transcript.model_validate(item)
        return None

    def get_summary(self, transcript_id: str) -> Summary | None:
        self.ensure_ready()
        for item in self._table_all("summaries"):
            if item.get("transcript_id") == transcript_id:
                return Summary.model_validate(item)
        return None

    def list_summaries(self, *, project_id: str | None = None) -> list[Summary]:
        self.ensure_ready()
        rows = [Summary.model_validate(item) for item in self._table_all("summaries")]
        if project_id is not None:
            rows = [row for row in rows if row.project_id == project_id]
        return rows

    def list_tags(self, workspace_id: str | None = None) -> list[Tag]:
        self.ensure_ready()
        rows = [Tag.model_validate(item) for item in self._table_all("tags")]
        if workspace_id is None:
            return rows
        return [row for row in rows if row.workspace_id == workspace_id]

    def list_insights(self, project_id: str | None = None) -> list[Insight]:
        self.ensure_ready()
        rows = [Insight.model_validate(item) for item in self._table_all("insights")]
        if project_id is not None:
            rows = [row for row in rows if row.project_id == project_id]
        return rows

    def _needs_seed(self, db: TinyDB) -> bool:
        return len(db.table(self._table_name)) == 0 or len(db.table("projects")) == 0

    def _insert_workspace_seed(self, db: TinyDB) -> None:
        if not self._seed_path.exists():
            raise FileNotFoundError(f"Seed file missing: {self._seed_path}")
        payload = json.loads(self._seed_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError(f"Workspace seed must be an object: {self._seed_path}")

        for name in TABLES:
            db.drop_table(name)

        project_ws = {
            item["id"]: item.get("workspace_id", DEFAULT_WORKSPACE_ID)
            for item in payload.get("projects", [])
            if isinstance(item, dict) and "id" in item
        }

        for name in TABLES:
            docs = payload.get(name, [])
            if not isinstance(docs, list) or not docs:
                continue
            if name == ANNOTATIONS_TABLE:
                docs = self._prepare_annotations(docs, project_ws)
            db.table(name).insert_multiple(docs)

    @staticmethod
    def _prepare_annotations(
        docs: list[dict[str, Any]],
        project_ws: dict[str, str],
    ) -> list[dict[str, Any]]:
        prepared: list[dict[str, Any]] = []
        for doc in docs:
            row = dict(doc)
            if "workspace_id" not in row:
                row["workspace_id"] = project_ws.get(
                    str(row.get("projectId")),
                    DEFAULT_WORKSPACE_ID,
                )
            prepared.append(Annotation.model_validate(row).to_storage())
        if not prepared:
            raise ValueError("Seed file has no annotations")
        return prepared

    def _table_all(self, table_name: str) -> list[dict[str, Any]]:
        db = TinyDB(self._db_path)
        try:
            return list(db.table(table_name).all())
        finally:
            db.close()

    def _read_annotations(self) -> list[Annotation]:
        return [Annotation.model_validate(item) for item in self._table_all(self._table_name)]


_default_repo: TinyDBAnnotationRepository | None = None


def get_repository() -> TinyDBAnnotationRepository:
    global _default_repo
    if _default_repo is None:
        _default_repo = TinyDBAnnotationRepository()
    return _default_repo
