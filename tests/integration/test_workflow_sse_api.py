"""Integration tests for SSE workflow event streaming."""

from __future__ import annotations

from fastapi.testclient import TestClient

from scholarmind.api.app import app
from scholarmind.api.routers import workflows as workflows_router
from scholarmind.orchestration.schemas import (
    JobStatus,
    StepStatus,
    WorkflowStep,
)
from scholarmind.orchestration.service import OrchestrationService
from scholarmind.orchestration.storage import WorkflowStorage


def _service_with_scripted_runner() -> tuple[OrchestrationService, WorkflowStorage]:
    """Runner that immediately writes 2 events and completes the job."""
    storage = WorkflowStorage()
    service = OrchestrationService(storage=storage)

    def scripted(job_id: str) -> None:
        storage.mark_running(job_id, WorkflowStep.PARSE)
        storage.append_event(
            job_id, WorkflowStep.PARSE, StepStatus.RUNNING, "start"
        )
        storage.append_event(
            job_id, WorkflowStep.PARSE, StepStatus.COMPLETED, "done"
        )
        storage.mark_completed(
            job_id,
            {
                "paper_id": "p1",
                "parse_status": "completed",
                "index_status": "completed",
                "graph_status": "completed",
                "node_count": 0,
                "edge_count": 0,
                "artifact_refs": {},
                "final_message": "ok",
            },
        )

    service.set_paper_process_runner(scripted)
    service.set_analysis_runner(lambda job_id: None)
    return service, storage


class TestSSEStream:
    def test_404_when_job_missing(self):
        service, _ = _service_with_scripted_runner()
        app.dependency_overrides[workflows_router._get_orchestration_service] = (
            lambda: service
        )
        client = TestClient(app)
        r = client.get("/workflows/jobs/no-such/events")
        assert r.status_code == 404

    def test_stream_emits_step_and_done_events(self):
        service, storage = _service_with_scripted_runner()
        app.dependency_overrides[workflows_router._get_orchestration_service] = (
            lambda: service
        )
        client = TestClient(app)

        # Start a job. Its scripted runner will complete it via BackgroundTasks
        # AFTER the response is delivered by TestClient. To make sure the job
        # is already completed when we open the SSE stream, we invoke the
        # runner synchronously here.
        started = client.post("/workflows/process/paper-x").json()
        job_id = started["job_id"]

        # Verify runner ran (TestClient blocks until background tasks finish).
        job = service.get_job(job_id)
        assert job.status == JobStatus.COMPLETED

        # Now open SSE stream and read the full body. Since job is already
        # completed, the generator should emit backlog step events then done
        # and exit immediately.
        with client.stream("GET", f"/workflows/jobs/{job_id}/events") as resp:
            assert resp.status_code == 200
            body = "".join(resp.iter_text())

        assert "event: step" in body
        assert "event: done" in body
        assert "completed" in body
