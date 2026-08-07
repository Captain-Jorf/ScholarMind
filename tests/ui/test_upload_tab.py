"""Integration tests for the Upload UI tab."""

from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from scholarmind.api.app import app
from scholarmind.api.dependencies import (
    get_paper_repository,
    get_upload_service,
)
from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus


def _uploaded_paper(paper_id: str = "up1", title: str = "My PDF") -> Paper:
    return Paper(
        id=paper_id,
        source=PaperSource.UPLOAD,
        source_id=paper_id,
        title=title,
        authors=[],
        abstract="",
        url_landing="",
        url_pdf=None,
        is_open_access=False,
        pdf_local_path="/tmp/" + paper_id + ".pdf",
        status=PaperStatus.UPLOADED,
    )


class TestUploadPageRender:
    def test_get_upload_page_returns_200(self):
        client = TestClient(app)
        r = client.get("/ui/upload")
        assert r.status_code == 200

    def test_page_has_dropzone_and_form(self):
        client = TestClient(app)
        r = client.get("/ui/upload")
        html = r.text
        assert 'id="sm-upload-form"' in html
        assert 'id="sm-dropzone"' in html
        assert 'id="sm-upload-file"' in html
        assert 'id="sm-upload-autostart"' in html
        assert 'id="sm-upload-submit"' in html
        assert 'id="sm-upload-progress-bar"' in html

    def test_page_tab_is_active(self):
        client = TestClient(app)
        r = client.get("/ui/upload")
        assert "is-active" in r.text
        assert 'href="/ui/upload"' in r.text


class TestUploadFlowSubmission:
    def test_upload_endpoint_persists_paper(self, minimal_pdf_bytes):
        fake_upload = MagicMock()
        fake_upload.save.return_value = _uploaded_paper("up1", "Sample")
        fake_repo = MagicMock()

        app.dependency_overrides[get_upload_service] = lambda: fake_upload
        app.dependency_overrides[get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.post(
                "/library/upload",
                files={"file": ("sample.pdf", minimal_pdf_bytes, "application/pdf")},
            )
            assert r.status_code == 200
            data = r.json()
            assert data["id"] == "up1"
            assert data["title"] == "Sample"
            assert data["status"] == "uploaded"

            fake_upload.save.assert_called_once()
            kwargs = fake_upload.save.call_args.kwargs
            assert kwargs["filename"] == "sample.pdf"
            assert kwargs["content"] == minimal_pdf_bytes
            fake_repo.add.assert_called_once()
        finally:
            app.dependency_overrides.pop(get_upload_service, None)
            app.dependency_overrides.pop(get_paper_repository, None)

    def test_upload_endpoint_rejects_invalid_pdf(self):
        from scholarmind.ingestion.errors import InvalidPDFError

        fake_upload = MagicMock()
        fake_upload.save.side_effect = InvalidPDFError("not a pdf")
        fake_repo = MagicMock()

        app.dependency_overrides[get_upload_service] = lambda: fake_upload
        app.dependency_overrides[get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.post(
                "/library/upload",
                files={"file": ("bad.pdf", b"not a real pdf", "application/pdf")},
            )
            assert r.status_code == 400
            fake_repo.add.assert_not_called()
        finally:
            app.dependency_overrides.pop(get_upload_service, None)
            app.dependency_overrides.pop(get_paper_repository, None)


class TestStaticAssetsUpdatedForUpload:
    def test_app_js_contains_upload_hook(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.js")
        assert r.status_code == 200
        assert "sm-upload-form" in r.text
        assert "/library/upload" in r.text
        assert "sm-dropzone" in r.text

    def test_app_css_contains_dropzone(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.css")
        assert r.status_code == 200
        assert ".sm-dropzone" in r.text
        assert ".sm-progress-full" in r.text
