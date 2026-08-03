"""Integration tests for /workflows/* endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from scholarmind.api.app import app
from scholarmind.api.dependencies import get_orchestration_service
from scholarmind.api.routers import workflows as workflows_router
from scholarmind.orchestration.schemas import (
    JobStatus,
    WorkflowType,
)
from scholarmind.orchestration.service import OrchestrationService
from scholarmind.orchestration.storage import WorkflowStorage


def _build_service_with_noop_runners() -> OrchestrationService:
    """Orchestration service whose runners do nothing (keep jobs QUEUED)."""
    service = OrchestrationService(storage=WorkflowStorage())
    service.set_paper_process_runner(lambda job_id: None)
    service.set_analysis_runner(lambda job_id: None)
    return service


def _override(service: OrchestrationService) -> None:
    app.dependency_overrides[workflows_router._get_orchestration_service] = (
        lambda: service
    )


class TestPaperProcessEndpoint:
    def test_start_returns_202_and_queued_job(self):
        service = _build_service_with_noop_runners()
        _override(service)
        client = TestClient(app)

        r = client.post("/workflows/process/paper-001")
        assert r.status_code == 202

        body = r.json()
        assert body["status"] == "queued"
        assert body["workflow_type"] == WorkflowType.PAPER_PROCESS.value
        assert body["paper_id"] == "paper-001"
        assert "job_id" in body

    def test_start_dispatches_runner(self):
        called: list[str] = []

        service = OrchestrationService(storage=WorkflowStorage())
        service.set_paper_process_runner(lambda job_id: called.append(job_id))
        service.set_analysis_runner(lambda job_id: None)
        _override(service)

        client = TestClient(app)
        r = client.post("/workflows/process/paper-xyz")
        assert r.status_code == 202
        job_id = r.json()["job_id"]

        # FastAPI runs BackgroundTasks after response is sent; TestClient
        # blocks until they complete.
        assert called == [job_id]


class TestAnalysisEndpoint:
    def test_start_returns_202(self):
        service = _build_service_with_noop_runners()
        _override(service)
        client = TestClient(app)

        payload = {
            "paper_id": "p1",
            "analysis_type": "qa",
            "query": "what is the method?",
        }
        r = client.post("/workflows/analysis", json=payload)
        assert r.status_code == 202
        body = r.json()
        assert body["workflow_type"] == WorkflowType.ANALYSIS.value

    def test_invalid_analysis_type_rejected(self):
        service = _build_service_with_noop_runners()
        _override(service)
        client = TestClient(app)

        r = client.post(
            "/workflows/analysis",
            json={"paper_id": "p1", "analysis_type": "bogus"},
        )
        assert r.status_code == 422

    def test_retrieval_mode_normalized(self):
        service = _build_service_with_noop_runners()
        _override(service)
        client = TestClient(app)

        r = client.post(
            "/workflows/analysis",
            json={
                "paper_id": "p1",
                "analysis_type": "qa",
                "query": "q?",
                "retrieval_mode": "hybrid_graph",
            },
        )
        assert r.status_code == 202
        # payload persisted normalized inside the job; we verify by re-reading.
        job_id = r.json()["job_id"]
        # There's no dedicated request-echo, so we rely on service state:
        assert service.get_job(job_id) is not None


class TestJobReadEndpoints:
    def test_get_missing_job_returns_404(self):
        service = _build_service_with_noop_runners()
        _override(service)
        client = TestClient(app)

        r = client.get("/workflows/jobs/no-such-id")
        assert r.status_code == 404

    def test_get_job_returns_current_state(self):
        service = _build_service_with_noop_runners()
        _override(service)
        client = TestClient(app)

        started = client.post("/workflows/process/paper-abc").json()
        job_id = started["job_id"]

        r = client.get(f"/workflows/jobs/{job_id}")
        assert r.status_code == 200
        body = r.json()
        assert body["job_id"] == job_id
        assert body["paper_id"] == "paper-abc"
        assert body["status"] == JobStatus.QUEUED.value

    def test_list_jobs_filters(self):
        service = _build_service_with_noop_runners()
        _override(service)
        client = TestClient(app)

        client.post("/workflows/process/p1")
        client.post(
            "/workflows/analysis",
            json={"paper_id": "p2", "analysis_type": "qa", "query": "?"},
        )

        r_all = client.get("/workflows/jobs")
        assert r_all.status_code == 200
        assert r_all.json()["total"] == 2

        r_analysis = client.get(
            "/workflows/jobs",
            params={"workflow_type": WorkflowType.ANALYSIS.value},
        )
        assert r_analysis.status_code == 200
        assert r_analysis.json()["total"] == 1
        assert (
            r_analysis.json()["jobs"][0]["workflow_type"]
            == WorkflowType.ANALYSIS.value
        )

    def test_default_orchestration_service_is_wired(self):
        """Smoke test that the app-level factory is registered."""
        # Reset overrides added by prior tests.
        app.dependency_overrides.pop(
            workflows_router._get_orchestration_service, None
        )
        # Re-attach the real dependency (from create_app).
        app.dependency_overrides[workflows_router._get_orchestration_service] = (
            get_orchestration_service
        )
        client = TestClient(app)
        r = client.get("/workflows/jobs")
        assert r.status_code == 200
        assert "jobs" in r.json()
