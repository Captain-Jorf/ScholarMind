"""Integration tests for the Analyze UI tab."""

from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from scholarmind.analysis.schemas import QAResponse, SummaryResponse
from scholarmind.api.app import app
from scholarmind.api.routers import analysis as analysis_router
from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus
from scholarmind.persian.schemas import PersianExplanationResponse
from scholarmind.retrieval.schemas import Citation
from scholarmind.ui import routes as ui_routes


def _paper(paper_id: str, title: str = "T") -> Paper:
    return Paper(
        id=paper_id,
        source=PaperSource.UPLOAD,
        source_id=paper_id,
        title=title,
        authors=[],
        year=2024,
        abstract="",
        url_landing="",
        url_pdf=None,
        is_open_access=False,
        pdf_local_path="/tmp/" + paper_id + ".pdf",
        status=PaperStatus.DOWNLOADED,
    )


def _citation(paper_id: str = "p1", title: str = "Attention") -> Citation:
    return Citation(
        chunk_id="c1",
        paper_id=paper_id,
        paper_title=title,
        section_name="method",
        page_number=3,
    )


class TestAnalyzePageRender:
    def test_get_analyze_page_returns_200(self):
        fake_repo = MagicMock()
        fake_repo.list.return_value = []

        app.dependency_overrides[ui_routes._get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.get("/ui/analyze")
            assert r.status_code == 200
        finally:
            app.dependency_overrides.pop(ui_routes._get_paper_repository, None)

    def test_page_has_form_and_fields(self):
        fake_repo = MagicMock()
        fake_repo.list.return_value = [_paper("p1", "Attention")]

        app.dependency_overrides[ui_routes._get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.get("/ui/analyze")
            html = r.text
            assert 'id="sm-analyze-form"' in html
            assert 'id="sm-analyze-type"' in html
            assert 'id="sm-analyze-paper"' in html
            assert 'id="sm-analyze-query"' in html
            assert 'name="retrieval_mode"' in html
            assert 'value="dense"' in html
            assert 'value="hybrid"' in html
            assert 'value="graph"' in html
            assert 'value="hybrid_graph"' in html
            assert 'value="qa"' in html
            assert 'value="summarize"' in html
            assert 'value="summarize-section"' in html
            assert 'value="explain-persian"' in html
            assert 'value="generate-code"' in html
            assert "data-citation-block" in html
            assert "data-citation-chips" in html
            assert 'value="p1"' in html
            assert "Attention" in html
        finally:
            app.dependency_overrides.pop(ui_routes._get_paper_repository, None)

    def test_preselected_paper_from_query_string(self):
        fake_repo = MagicMock()
        fake_repo.list.return_value = [
            _paper("p1", "Attention"),
            _paper("p2", "BERT"),
        ]

        app.dependency_overrides[ui_routes._get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.get("/ui/analyze?paper_id=p2")
            html = r.text
            assert 'value="p2"' in html
            assert 'selected' in html
        finally:
            app.dependency_overrides.pop(ui_routes._get_paper_repository, None)


class TestAnalyzeApiFlows:
    def test_qa_endpoint_returns_answer_with_citations(self):
        fake = MagicMock()
        fake.qa.return_value = QAResponse(
            question="Q?",
            answer="A.",
            citations=[_citation()],
            weak_context=False,
        )

        app.dependency_overrides[analysis_router._get_analysis_service] = lambda: fake
        try:
            client = TestClient(app)
            r = client.post(
                "/analysis/qa",
                json={"question": "Q?", "paper_ids": ["p1"], "top_k": 5},
            )
            assert r.status_code == 200
            data = r.json()
            assert data["answer"] == "A."
            assert data["citations"][0]["paper_title"] == "Attention"
            assert data["weak_context"] is False
        finally:
            app.dependency_overrides.pop(analysis_router._get_analysis_service, None)

    def test_summarize_endpoint_returns_summary(self):
        fake = MagicMock()
        fake.summarize.return_value = SummaryResponse(
            summary="S.",
            citations=[_citation()],
            weak_context=False,
        )

        app.dependency_overrides[analysis_router._get_analysis_service] = lambda: fake
        try:
            client = TestClient(app)
            r = client.post(
                "/analysis/summarize",
                json={"paper_ids": None, "top_k": 10},
            )
            assert r.status_code == 200
            data = r.json()
            assert data["summary"] == "S."
        finally:
            app.dependency_overrides.pop(analysis_router._get_analysis_service, None)

    def test_explain_persian_endpoint_returns_persian_output(self):
        fake = MagicMock()
        fake.explain_persian.return_value = PersianExplanationResponse(
            question="چیست؟",
            explanation="این یک توضیح فارسی است.",
            citations=[_citation()],
            weak_context=False,
            style="summary",
        )

        app.dependency_overrides[analysis_router._get_analysis_service] = lambda: fake
        try:
            client = TestClient(app)
            r = client.post(
                "/analysis/explain-persian",
                json={
                    "question": "چیست؟",
                    "paper_ids": ["p1"],
                    "top_k": 5,
                    "style": "summary",
                },
            )
            assert r.status_code == 200
            data = r.json()
            assert "توضیح فارسی" in data["explanation"]
        finally:
            app.dependency_overrides.pop(analysis_router._get_analysis_service, None)


class TestStaticAssetsUpdatedForAnalyze:
    def test_app_js_contains_analyze_hook(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.js")
        assert r.status_code == 200
        assert "sm-analyze-form" in r.text
        assert "/analysis/qa" in r.text
        assert "/analysis/summarize" in r.text
        assert "/analysis/summarize-section" in r.text
        assert "/analysis/explain-persian" in r.text
        assert "/analysis/generate-code" in r.text

    def test_app_css_contains_analyze_styles(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.css")
        assert r.status_code == 200
        assert ".sm-analyze-output" in r.text
        assert ".sm-code-block" in r.text
        assert ".sm-citation-chip" in r.text
