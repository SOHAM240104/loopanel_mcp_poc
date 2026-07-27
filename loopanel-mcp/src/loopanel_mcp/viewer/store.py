from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass

from loopanel_mcp.config import VIEWER_TTL_SECONDS


@dataclass(frozen=True)
class StoredHtml:
    html: str
    expires_at: float


class HtmlArtifactStore:
    """In-memory HTML artifacts with TTL (no disk writes)."""

    def __init__(self, ttl_seconds: int = VIEWER_TTL_SECONDS) -> None:
        self._ttl = max(1, ttl_seconds)
        self._lock = threading.Lock()
        self._items: dict[str, StoredHtml] = {}

    def put(self, html: str, *, ttl_seconds: int | None = None) -> str:
        ttl = self._ttl if ttl_seconds is None else max(1, ttl_seconds)
        artifact_id = secrets.token_urlsafe(12)
        expires_at = time.monotonic() + ttl
        with self._lock:
            self._purge_locked()
            self._items[artifact_id] = StoredHtml(html=html, expires_at=expires_at)
        return artifact_id

    def get(self, artifact_id: str) -> str | None:
        with self._lock:
            self._purge_locked()
            item = self._items.get(artifact_id)
            if item is None:
                return None
            return item.html

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def _purge_locked(self) -> None:
        now = time.monotonic()
        expired = [key for key, value in self._items.items() if value.expires_at <= now]
        for key in expired:
            del self._items[key]
