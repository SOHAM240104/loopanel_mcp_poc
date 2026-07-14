from __future__ import annotations

import json
import threading
from pathlib import Path

from tinydb import Query, TinyDB

from loopanel_mcp.config import ANNOTATIONS_TABLE, DB_PATH, SEED_PATH
from loopanel_mcp.domain.models import Annotation


class TinyDBAnnotationRepository:
    """Local document store mirroring Firestore annotation shape."""

    def __init__(
        self,
        db_path: Path = DB_PATH,
        seed_path: Path = SEED_PATH,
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
                table = db.table(self._table_name)
                if len(table) == 0:
                    self._insert_seed(table)
            finally:
                db.close()
            self._ready = True

    def list_all(self, workspace_id: str | None = None) -> list[Annotation]:
        self.ensure_ready()
        rows = self._read_all()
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

    def _read_all(self) -> list[Annotation]:
        db = TinyDB(self._db_path)
        try:
            raw = db.table(self._table_name).all()
        finally:
            db.close()
        return [Annotation.model_validate(item) for item in raw]

    def _insert_seed(self, table) -> int:
        if not self._seed_path.exists():
            raise FileNotFoundError(f"Seed file missing: {self._seed_path}")
        payload = json.loads(self._seed_path.read_text(encoding="utf-8"))
        docs = payload.get("annotations", payload)
        if not isinstance(docs, list) or not docs:
            raise ValueError(f"Seed file has no annotations: {self._seed_path}")
        # validate before insert
        validated = [Annotation.model_validate(doc).to_storage() for doc in docs]
        table.insert_multiple(validated)
        return len(validated)


_default_repo: TinyDBAnnotationRepository | None = None


def get_repository() -> TinyDBAnnotationRepository:
    global _default_repo
    if _default_repo is None:
        _default_repo = TinyDBAnnotationRepository()
    return _default_repo
