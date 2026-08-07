"""Integration tests for the Search UI tab."""

from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from scholarmind.api.app import app
from scholarmind.api.dependencies import (
    get_discovery_service,
    get_paper_repository,
)
from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus


def _make_paper(paper_id: str, title: str, source: PaperSource) -> Paper:
    return Paper(
        id=paper_id,
        source=source,
        source_id=paper_id,
        title=title,
        authors=["Alice", "Bob"],
        year=2024,
        abstract="An abstract.",
        url_landing="https://example.com/" + paper_id,
        url_pdf="https://example.com/" + paper_id + ".pdf",
        is_open_access=True,
        pdf_local_path=None,
        status=PaperStatus.DISCOVERED,
    )


class TestSearchPageRender:
    def test_get_search_page_returns_200(self):
        client = TestClient(app)
        r = client.get("/ui/search")
        assert r.status_code == 200

    def test_page_has_form_and_expected_fields(self):
        client = TestClient(app)
        r = client.get("/ui/search")
        html = r.text
        assert 'id="sm-search-form"' in html
        assert 'id="sm-search-query"' in html
        assert 'id="sm-search-limit"' in html
        assert 'name="sources"' in html
        assert 'value="arxiv"' in html
        assert 'value="openalex"' in html
        assert 'value="semantic_scholar"' in html
        assert 'id="sm-search-results-body"' in html

    def test_page_tab_is_active(self):
        client = TestClient(app)
        r = client.get("/ui/search")
        assert "is-active" in r.text
        assert 'href="/ui/search"' in r.text


class TestSearchFlowSubmission:
    def test_search_endpoint_returns_papers(self):
        fake_service = MagicMock()
        fake_service.search.return_value = (
            [
                _make_paper("p1", "Attention", PaperSource.ARXIV),
                _make_paper("p2", "BERT", PaperSource.OPENALEX),
            ],
            2,
        )

        fake_repo = MagicMock()

        app.dependency_overrides[get_discovery_service] = lambda: fake_service
        app.dependency_overrides[get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.post(
                "/discovery/search",
                json={
                    "query": "attention",
                    "limit": 5,
                    "sources": ["arxiv", "openalex"],
                },
            )
            assert r.status_code == 200
            data = r.json()
            assert data["deduplicated_count"] == 2
            assert data["total"] == 2
            assert len(data["papers"]) == 2
            titles = {p["title"] for p in data["papers"]}
            assert titles == {"Attention", "BERT"}
        finally:
            app.dependency_overrides.pop(get_discovery_service, None)
            app.dependency_overrides.pop(get_paper_repository, None)

    def test_search_stores_papers_via_repository(self):
        fake_service = MagicMock()
        paper = _make_paper("p1", "Attention", PaperSource.ARXIV)
        fake_service.search.return_value = ([paper], 1)

        fake_repo = MagicMock()

        app.dependency_overrides[get_discovery_service] = lambda: fake_service
        app.dependency_overrides[get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.post(
                "/discovery/search",
                json={
                    "query": "attention",
                    "limit": 5,
                    "sources": ["arxiv"],
                },
            )
            assert r.status_code == 200
            fake_repo.add.assert_called_once()
            called_with = fake_repo.add.call_args.args[0]
            assert called_with.id == "p1"
        finally:
            app.dependency_overrides.pop(get_discovery_service, None)
            app.dependency_overrides.pop(get_paper_repository, None)


class TestStaticAssetsUpdated:
    def test_app_js_contains_search_hook(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.js")
        assert r.status_code == 200
        assert "sm-search-form" in r.text
        assert "/discovery/search" in r.text
        assert "/discovery/download" in r.text

    def test_app_css_contains_form_and_source_badge(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.css")
        assert r.status_code == 200
        assert ".sm-form" in r.text
        assert ".sm-badge-source" in r.text
