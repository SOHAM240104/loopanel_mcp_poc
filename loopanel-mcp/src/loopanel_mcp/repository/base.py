from __future__ import annotations

from typing import Protocol

from loopanel_mcp.domain.models import Annotation


class AnnotationRepository(Protocol):
    """Persistence boundary for annotation documents."""

    def list_all(self, workspace_id: str | None = None) -> list[Annotation]:
        ...

    def list_by_transcript(self, transcript_id: str) -> list[Annotation]:
        ...

    def ensure_ready(self) -> None:
        """Idempotent bootstrap (seed empty local store)."""
        ...
