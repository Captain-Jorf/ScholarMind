"""Integration tests for the Compare UI tab."""

from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from scholarmind.analysis.schemas import ComparedAspect, CompareResponse
from scholarmind.api.app import app
from scholarmind.api.routers import analysis as analysis_router
from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus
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


def _cit(paper_id: str, title: str) -> Citation:
    return Citation(
        chunk_id="c-" + paper_id,
        paper_id=paper_id,
        paper_title=title,
        section_name="method",
        page_number=1,
    )


class TestComparePageRender:
    def test_get_compare_page_returns_200(self):
        fake_repo = MagicMock()
        fake_repo.list.return_value = []

        app.dependency_overrides[ui_routes._get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.get("/ui/compare")
            assert r.status_code == 200
        finally:
            app.dependency_overrides.pop(ui_routes._get_paper_repository, None)

    def test_page_has_form_and_paper_options(self):
        fake_repo = MagicMock()
        fake_repo.list.return_value = [
            _paper("p1", "Attention"),
            _paper("p2", "BERT"),
        ]

        app.dependency_overrides[ui_routes._get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.get("/ui/compare")
            html = r.text
            assert 'id="sm-compare-form"' in html
            assert 'id="sm-compare-paper-a"' in html
            assert 'id="sm-compare-paper-b"' in html
            assert 'id="sm-compare-aspects"' in html
            assert 'id="sm-compare-top-k"' in html
            assert "Attention" in html
            assert "BERT" in html
            assert 'value="p1"' in html
            assert 'value="p2"' in html
            assert "method, results, contribution" in html
        finally:
            app.dependency_overrides.pop(ui_routes._get_paper_repository, None)


class TestCompareApiFlow:
    def test_compare_endpoint_returns_aspects(self):
        fake = MagicMock()
        fake.compare.return_value = CompareResponse(
            paper_id_a="p1",
            paper_id_b="p2",
            aspects=[
                ComparedAspect(
                    aspect="method",
                    summary_a="A method",
                    summary_b="B method",
                    differences="A uses X while B uses Y.",
                    citations_a=[_cit("p1", "Attention")],
                    citations_b=[_cit("p2", "BERT")],
                    weak_a=False,
                    weak_b=False,
                ),
                ComparedAspect(
                    aspect="results",
                    summary_a="A results",
                    summary_b="B results",
                    differences="A reports higher score.",
                    citations_a=[],
                    citations_b=[],
                    weak_a=True,
                    weak_b=False,
                ),
            ],
        )

        app.dependency_overrides[analysis_router._get_analysis_service] = lambda: fake
        try:
            client = TestClient(app)
            r = client.post(
                "/analysis/compare",
                json={
                    "paper_id_a": "p1",
                    "paper_id_b": "p2",
                    "aspects": ["method", "results"],
                    "top_k": 3,
                },
            )
            assert r.status_code == 200
            data = r.json()
            assert data["paper_id_a"] == "p1"
            assert data["paper_id_b"] == "p2"
            assert len(data["aspects"]) == 2
            assert data["aspects"][0]["aspect"] == "method"
            assert data["aspects"][0]["summary_a"] == "A method"
            assert data["aspects"][1]["weak_a"] is True
        finally:
            app.dependency_overrides.pop(analysis_router._get_analysis_service, None)


class TestStaticAssetsUpdatedForCompare:
    def test_app_js_contains_compare_hook(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.js")
        assert r.status_code == 200
        assert "sm-compare-form" in r.text
        assert "/analysis/compare" in r.text

    def test_app_css_contains_compare_styles(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.css")
        assert r.status_code == 200
        assert ".sm-compare-grid" in r.text
        assert ".sm-compare-side" in r.text
