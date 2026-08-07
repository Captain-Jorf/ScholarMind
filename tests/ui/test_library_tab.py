"""Integration tests for the Library UI tab."""

from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from scholarmind.api.app import app
from scholarmind.api.dependencies import get_paper_repository
from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus
from scholarmind.ui import routes as ui_routes


def _paper(paper_id: str, title: str = "T") -> Paper:
    return Paper(
        id=paper_id,
        source=PaperSource.UPLOAD,
        source_id=paper_id,
        title=title,
        authors=["Alice", "Bob", "Carol", "Dave"],
        year=2024,
        abstract="",
        url_landing="",
        url_pdf=None,
        is_open_access=False,
        pdf_local_path="/tmp/" + paper_id + ".pdf",
        status=PaperStatus.DOWNLOADED,
    )


class TestLibraryPageRender:
    def test_empty_library_renders(self):
        fake_repo = MagicMock()
        fake_repo.list.return_value = []

        app.dependency_overrides[ui_routes._get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.get("/ui/library")
            assert r.status_code == 200
            assert "Library" in r.text
            assert "No papers yet" in r.text
        finally:
            app.dependency_overrides.pop(ui_routes._get_paper_repository, None)

    def test_library_lists_papers(self):
        fake_repo = MagicMock()
        fake_repo.list.return_value = [
            _paper("p1", "Attention"),
            _paper("p2", "BERT"),
        ]

        app.dependency_overrides[ui_routes._get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.get("/ui/library")
            assert r.status_code == 200
            html = r.text
            assert "Attention" in html
            assert "BERT" in html
            assert 'data-library-row' in html
            assert 'data-paper-id="p1"' in html
            assert 'data-paper-id="p2"' in html
            assert 'data-lib-action="reparse"' in html
            assert 'data-lib-action="reindex"' in html
            assert 'data-lib-action="build-graph"' in html
            assert 'data-lib-action="delete"' in html
            assert '/ui/analyze?paper_id=p1' in html
        finally:
            app.dependency_overrides.pop(ui_routes._get_paper_repository, None)

    def test_library_shows_author_et_al(self):
        fake_repo = MagicMock()
        fake_repo.list.return_value = [_paper("p1", "Attention")]

        app.dependency_overrides[ui_routes._get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.get("/ui/library")
            assert "et al." in r.text
        finally:
            app.dependency_overrides.pop(ui_routes._get_paper_repository, None)


class TestLibraryActionsWireToApi:
    def test_delete_endpoint_returns_ok(self):
        fake_repo = MagicMock()
        fake_repo.delete.return_value = True

        app.dependency_overrides[get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.delete("/library/papers/p1")
            assert r.status_code == 200
            data = r.json()
            assert data["status"] == "deleted"
            assert data["paper_id"] == "p1"
            fake_repo.delete.assert_called_once_with("p1")
        finally:
            app.dependency_overrides.pop(get_paper_repository, None)

    def test_delete_endpoint_404_when_missing(self):
        fake_repo = MagicMock()
        fake_repo.delete.return_value = False

        app.dependency_overrides[get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.delete("/library/papers/does-not-exist")
            assert r.status_code == 404
        finally:
            app.dependency_overrides.pop(get_paper_repository, None)


class TestStaticAssetsUpdatedForLibrary:
    def test_app_js_contains_library_hook(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.js")
        assert r.status_code == 200
        assert "sm-library-table" in r.text
        assert "/library/papers/" in r.text
        assert "/parsing/parse/" in r.text
        assert "/indexing/index/" in r.text
        assert "/graph/build/" in r.text

    def test_app_css_contains_library_styles(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.css")
        assert r.status_code == 200
        assert ".sm-lib-actions" in r.text
        assert ".sm-badge-lib-yes" in r.text
        assert ".sm-btn-danger" in r.text
