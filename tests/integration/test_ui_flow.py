"""Integration tests for the UI (Jinja2 templates)."""

from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from scholarmind.api.app import app
from scholarmind.api.routers import workflows as workflows_router
from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus
from scholarmind.orchestration.schemas import (
    PaperProcessRequest,
)
from scholarmind.orchestration.service import OrchestrationService
from scholarmind.orchestration.storage import WorkflowStorage
from scholarmind.ui import routes as ui_routes


def _make_paper(paper_id: str, title: str = "T") -> Paper:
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
        pdf_local_path="/tmp/x.pdf",
        status=PaperStatus.DOWNLOADED,
    )


def _override_all(service: OrchestrationService, papers) -> None:
    app.dependency_overrides[workflows_router._get_orchestration_service] = (
        lambda: service
    )
    app.dependency_overrides[ui_routes._get_orchestration_service] = (
        lambda: service
    )
    app.dependency_overrides[ui_routes._get_paper_repository] = lambda: papers


def _service_with_noop_runners() -> OrchestrationService:
    svc = OrchestrationService(storage=WorkflowStorage())
    svc.set_paper_process_runner(lambda job_id: None)
    svc.set_analysis_runner(lambda job_id: None)
    return svc


class TestDashboardPage:
    def test_renders_with_empty_state(self):
        service = _service_with_noop_runners()
        papers = MagicMock()
        papers.list.return_value = []
        _override_all(service, papers)

        client = TestClient(app)
        r = client.get("/ui")
        assert r.status_code == 200
        assert "Dashboard" in r.text
        assert "ScholarMind" in r.text
        assert "No papers" in r.text

    def test_renders_papers_and_launch_button(self):
        service = _service_with_noop_runners()
        papers = MagicMock()
        papers.list.return_value = [
            _make_paper("p1", "Attention is all you need"),
            _make_paper("p2", "BERT"),
        ]
        _override_all(service, papers)

        client = TestClient(app)
        r = client.get("/ui")
        assert r.status_code == 200
        assert "Attention is all you need" in r.text
        assert "BERT" in r.text
        assert "data-launch-process" in r.text

    def test_renders_recent_jobs(self):
        service = _service_with_noop_runners()
        papers = MagicMock()
        papers.list.return_value = []
        _override_all(service, papers)

        # Create a job in-memory
        service.start_paper_process(PaperProcessRequest(paper_id="pX"))

        client = TestClient(app)
        r = client.get("/ui")
        assert r.status_code == 200
        assert "pX" in r.text
        assert "queued" in r.text.lower() or "running" in r.text.lower()


class TestWorkflowDetailPage:
    def test_404_when_missing(self):
        service = _service_with_noop_runners()
        papers = MagicMock()
        papers.list.return_value = []
        _override_all(service, papers)

        client = TestClient(app)
        r = client.get("/ui/workflows/no-such")
        assert r.status_code == 404

    def test_renders_existing_job(self):
        service = _service_with_noop_runners()
        papers = MagicMock()
        papers.list.return_value = []
        _override_all(service, papers)

        job = service.start_paper_process(PaperProcessRequest(paper_id="pY"))

        client = TestClient(app)
        r = client.get(f"/ui/workflows/{job.job_id}")
        assert r.status_code == 200
        assert job.job_id in r.text
        assert "pY" in r.text
        assert "Workflow detail" in r.text
        # runtime hook for JS
        assert "sm-job-runtime" in r.text
        assert f"/workflows/jobs/{job.job_id}/events" in r.text


class TestPlaceholderPages:
    def test_all_tabs_render(self):
        service = _service_with_noop_runners()
        papers = MagicMock()
        papers.list.return_value = []
        _override_all(service, papers)

        client = TestClient(app)

        for slug, title in [
            ("search", "Search"),
            ("upload", "Upload"),
            ("library", "Library"),
            ("analyze", "Analyze"),
            ("compare", "Compare"),
            ("graph", "Graph"),
            ("settings", "Settings"),
        ]:
            r = client.get(f"/ui/{slug}")
            assert r.status_code == 200, f"{slug} failed"
            assert title in r.text


class TestStaticAssets:
    def test_css_served(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.css")
        assert r.status_code == 200
        assert "--sm-bg" in r.text

    def test_js_served(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.js")
        assert r.status_code == 200
        assert "EventSource" in r.text or "fetch" in r.text
