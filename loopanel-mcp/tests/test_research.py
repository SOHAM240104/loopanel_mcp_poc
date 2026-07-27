from __future__ import annotations

from pathlib import Path

import pytest

from loopanel_mcp.domain.models import Annotation, Sentiment
from loopanel_mcp.config import VIEWER_PATH_PREFIX
from loopanel_mcp.formatting.markdown import label_safe, quotes_markdown
from loopanel_mcp.repository.tinydb_repo import TinyDBAnnotationRepository
from loopanel_mcp.services.charts import ChartRouter, ChartService, ChartType
from loopanel_mcp.services.charts.render import render_pie
from loopanel_mcp.services.markmap import MarkmapService, outline_to_tree
from loopanel_mcp.services.research import ResearchService

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SEED_SOURCE = PROJECT_ROOT / "data" / "seed_workspace.json"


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


def test_seed_loads_workspace(repo: TinyDBAnnotationRepository) -> None:
    rows = repo.list_all()
    assert len(rows) == 36
    assert all(isinstance(row, Annotation) for row in rows)
    assert any(row.project_name for row in rows)
    assert any(row.tags for row in rows)
    assert len(repo.list_projects()) == 4
    assert len(repo.list_transcripts()) == 8
    assert repo.get_summary("tr_q1_p1") is not None


def test_list_projects_has_names_and_summaries(repo: TinyDBAnnotationRepository) -> None:
    cards = ResearchService(repo).list_projects()
    names = {card.name for card in cards}
    assert "Mobile Onboarding — Q1" in names
    assert any(card.summary_highlights for card in cards)


def test_search_finds_bias(repo: TinyDBAnnotationRepository) -> None:
    hits = ResearchService(repo).search("bias")
    assert any("bias" in hit.text.lower() for hit in hits)


def test_search_by_tag(repo: TinyDBAnnotationRepository) -> None:
    hits = ResearchService(repo).search("", tag="friction")
    assert hits
    assert all(any("friction" == t.lower() for t in hit.tags) for hit in hits)


def test_absence_export(repo: TinyDBAnnotationRepository) -> None:
    hits = ResearchService(repo).search("export problems")
    assert hits == []
    md = quotes_markdown([], 'Search: “export problems”')
    assert "No matching quotes" in md
    assert "do not invent" in md.lower()


def test_count_honesty_notes_vs_participants(repo: TinyDBAnnotationRepository) -> None:
    svc = ResearchService(repo)
    rows = svc.find_quotes(tag="friction", limit=100)
    evidence = svc.evidence_counts(rows)
    assert evidence.note_count == len(rows)
    assert evidence.note_count > evidence.participant_count
    assert evidence.participants_with_email == evidence.participant_count
    assert "note" in evidence.caution.lower()
    breakdown = svc.sentiment_breakdown(tag="friction")
    assert breakdown.evidence is not None
    assert breakdown.evidence.note_count == evidence.note_count
    ws = svc.workspace_summary()
    assert ws.participant_count >= 1
    assert ws.annotation_count > ws.participant_count


def test_citations_include_project_name(repo: TinyDBAnnotationRepository) -> None:
    from loopanel_mcp.formatting.citations import to_citation

    hits = ResearchService(repo).search("onboarding")
    assert hits
    citation = to_citation(hits[0])
    assert citation.project_name
    md = quotes_markdown([citation], "Evidence")
    assert citation.project_name in md
    assert "Study:" in md


def test_date_and_project_filters(repo: TinyDBAnnotationRepository) -> None:
    svc = ResearchService(repo)
    q1 = svc.find_quotes(
        project_id="proj_mobile_onboarding_q1",
        date_from="2026-01-01",
        date_to="2026-03-31T23:59:59Z",
        limit=50,
    )
    assert q1
    assert all(item.project_id == "proj_mobile_onboarding_q1" for item in q1)

    later = svc.find_quotes(
        project_id="proj_mobile_onboarding_q1",
        date_from="2026-06-01",
        limit=50,
    )
    assert later == []


def test_transcript_detail_includes_summary(repo: TinyDBAnnotationRepository) -> None:
    detail = ResearchService(repo).transcript_detail("tr_q1_p1")
    assert detail is not None
    assert detail.summary_short
    assert detail.project_name == "Mobile Onboarding — Q1"
    assert detail.annotation_count >= 1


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
def test_charts_emit_png(repo: TinyDBAnnotationRepository, question: str) -> None:
    artifact = ChartService(ResearchService(repo)).generate(question)
    assert artifact.png[:8] == b"\x89PNG\r\n\x1a\n"
    assert artifact.open_url.startswith("data:image/png;base64,")


def test_find_quotes_sentiment_filter(repo: TinyDBAnnotationRepository) -> None:
    negatives = ResearchService(repo).find_quotes(sentiment=Sentiment.NEGATIVE)
    assert negatives
    assert all(item.data is Sentiment.NEGATIVE for item in negatives)


def test_label_safe() -> None:
    assert "(" not in label_safe("negative (4)")


def test_outline_to_tree() -> None:
    tree = outline_to_tree(
        "# Root\n\n## Theme A\n### negative (2)\n- quote one\n## Theme B\n- leaf\n"
    )
    assert tree["content"] == "Root"
    assert len(tree["children"]) == 2
    assert tree["children"][0]["content"] == "Theme A"
    assert tree["children"][0]["children"][0]["content"] == "negative (2)"


def test_markmap_publishes_http_viewer(repo: TinyDBAnnotationRepository) -> None:
    from loopanel_mcp.viewer import html_store
    from loopanel_mcp.viewer.urls import markmap_view_url

    html_store.clear()
    artifact = MarkmapService(ResearchService(repo)).generate(
        title="Test Map",
        query="bias",
    )
    assert artifact.open_url.startswith("http://")
    assert VIEWER_PATH_PREFIX in artifact.open_url
    assert "Open interactive map" in artifact.markdown
    assert artifact.tree["content"] == "Test Map"
    assert "Peer feedback" in artifact.outline or "bias" in artifact.outline.lower()

    artifact_id = artifact.open_url.rsplit("/", 1)[-1]
    assert html_store.get(artifact_id) is not None
    assert markmap_view_url(artifact_id) == artifact.open_url

    from loopanel_mcp.services.markmap import render_markmap_html

    html = render_markmap_html("Test Map", artifact.outline)
    assert 'class="markmap"' in html
    assert "markmap-autoloader" in html


def test_html_store_expires() -> None:
    import time

    from loopanel_mcp.viewer.store import HtmlArtifactStore, StoredHtml

    store = HtmlArtifactStore(ttl_seconds=3600)
    artifact_id = store.put("<html>hi</html>")
    assert store.get(artifact_id) == "<html>hi</html>"
    with store._lock:
        store._items[artifact_id] = StoredHtml(
            html="<html>hi</html>",
            expires_at=time.monotonic() - 1,
        )
    assert store.get(artifact_id) is None
