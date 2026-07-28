"""Looppanel annotation search: one scorer, rapidfuzz for typos."""

from __future__ import annotations

import re

from rapidfuzz import fuzz, process

from loopanel_mcp.models import THEME_CATALOG, Annotation, score_text

_WORD = re.compile(r"[a-z0-9']+")
_FUZZY_CUTOFF = 82  # rapidfuzz ratio 0–100
_MIN_LEN = 4


def search_score(annotation: Annotation, needle: str) -> float:
    """Score query ↔ annotation in [0, 1]. 0 = no match."""
    query = needle.lower().strip()
    if not query:
        return 0.0

    text = annotation.text.lower()
    blob = " ".join(
        filter(
            None,
            [
                annotation.text,
                annotation.data.value,
                annotation.file_name,
                annotation.transcript_id,
                annotation.project_name,
                annotation.project_id,
                " ".join(annotation.tags),
                annotation.question_text,
                annotation.email,
            ],
        )
    ).lower()

    if query in text:
        return 1.0
    if query in blob:
        return 0.95

    for theme in THEME_CATALOG:
        title = theme.title.lower()
        if (query in title or any(k in query or query in k for k in theme.keywords)) and score_text(
            annotation.text, theme.keywords
        ):
            return 0.85

    tokens = _WORD.findall(query)
    if not tokens:
        return 0.0

    words = _WORD.findall(blob)
    long_words = [w for w in words if len(w) >= _MIN_LEN]
    fuzzy_tokens = 0

    for token in tokens:
        if token in blob:
            continue
        if any(token in w or w in token for w in words):
            continue
        if len(token) < _MIN_LEN:
            return 0.0
        if process.extractOne(token, long_words, scorer=fuzz.ratio, score_cutoff=_FUZZY_CUTOFF):
            fuzzy_tokens += 1
            continue
        if len(tokens) == 1 and len(query) >= _MIN_LEN:
            ratio = fuzz.partial_ratio(query, text) / 100
            return 0.55 * ratio if ratio >= 0.58 else 0.0
        return 0.0

    return 0.75 - 0.05 * fuzzy_tokens
