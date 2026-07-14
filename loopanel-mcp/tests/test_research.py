from __future__ import annotations

from pathlib import Path

import pytest

from loopanel_mcp.domain.models import Annotation, Sentiment
from loopanel_mcp.formatting.markdown import mermaid_safe
from loopanel_mcp.repository.tinydb_repo import TinyDBAnnotationRepository
from loopanel_mcp.services.charts import ChartRouter, ChartService, ChartType
from loopanel_mcp.services.charts.render import render_pie
from loopanel_mcp.services.research import ResearchService

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SEED_SOURCE = PROJECT_ROOT / "data" / "seed_annotations.json"


@pytest.fixture()
def repo(tmp_path: Path) -> TinyDBAnnotationRepository:
    seed = tmp_path / "seed.json"
    seed.write_text(SEED_SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
    repository = TinyDBAnnotationRepository(
        db_path=tmp_path / "db.json",
        seed_path=seed,
    )
    repository.ensure_ready()
    return repository


def test_seed_loads_twenty_annotations(repo: TinyDBAnnotationRepository) -> None:
    rows = repo.list_all()
    assert len(rows) == 20
    assert all(isinstance(row, Annotation) for row in rows)


def test_search_finds_bias(repo: TinyDBAnnotationRepository) -> None:
    hits = ResearchService(repo).search("bias")
    assert any("bias" in hit.text.lower() for hit in hits)


def test_theme_synthesis(repo: TinyDBAnnotationRepository) -> None:
    titles = {theme.title for theme in ResearchService(repo).synthesize_themes()}
    assert "Peer feedback bias" in titles


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("how's overall sentiment?", ChartType.PIE),
        ("what are the biggest themes?", ChartType.THEME_BAR),
        ("when does bias appear in the call?", ChartType.TIMELINE),
        ("compare transcripts on negative quotes", ChartType.COMPARE),
        ("top ranked pain points", ChartType.RANKED),
    ],
)
def test_chart_router(question: str, expected: ChartType) -> None:
    assert ChartRouter().detect(question) is expected


def test_render_pie_is_valid_png() -> None:
    png = render_pie("Sentiment", [("Negative", 9), ("Positive", 7), ("Neutral", 4)])
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize(
    "question",
    [
        "how's overall sentiment?",
        "what are the biggest themes?",
        "when does bias appear in the call?",
        "compare transcripts on negative quotes",
        "top ranked pain points",
    ],
)
def test_charts_emit_png(repo: TinyDBAnnotationRepository, question: str, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(
        "loopanel_mcp.services.charts.service.EXPORTS_DIR",
        tmp_path / "charts",
    )
    artifact = ChartService(ResearchService(repo)).generate(question)
    assert artifact.png[:8] == b"\x89PNG\r\n\x1a\n"
    assert artifact.path.exists()


def test_find_quotes_sentiment_filter(repo: TinyDBAnnotationRepository) -> None:
    negatives = ResearchService(repo).find_quotes(sentiment=Sentiment.NEGATIVE)
    assert negatives
    assert all(item.data is Sentiment.NEGATIVE for item in negatives)


def test_mermaid_safe() -> None:
    assert "(" not in mermaid_safe("negative (4)")
