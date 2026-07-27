from __future__ import annotations

from loopanel_mcp.domain.models import Annotation, Citation


def ms_to_timestamp(ms: int) -> str:
    total_sec = max(0, int(ms)) // 1000
    minutes, seconds = divmod(total_sec, 60)
    return f"{minutes}:{seconds:02d}"


def to_citation(annotation: Annotation) -> Citation:
    start = annotation.start_ms
    end = annotation.end_ms
    return Citation(
        id=annotation.id,
        quote=annotation.text,
        sentiment=annotation.data,
        color=annotation.color,
        timestamp=ms_to_timestamp(start),
        timestamp_range=f"{ms_to_timestamp(start)}–{ms_to_timestamp(end)}",
        start_ms=start,
        end_ms=end,
        video=annotation.file_name,
        transcript_id=annotation.transcript_id,
        workspace_id=annotation.workspace_id,
        type=annotation.type,
        project_id=annotation.project_id,
        project_name=annotation.project_name,
        tags=list(annotation.tags),
        email=annotation.email,
        question_text=annotation.question_text,
    )
