"""Unit tests for the orchestration service."""

from __future__ import annotations

from scholarmind.orchestration.schemas import (
    AnalysisWorkflowRequest,
    JobStatus,
    PaperProcessRequest,
    WorkflowType,
)
from scholarmind.orchestration.service import OrchestrationService
from scholarmind.orchestration.storage import WorkflowStorage


class TestOrchestrationService:
    def test_start_paper_process_creates_queued_job(self):
        storage = WorkflowStorage()
        service = OrchestrationService(storage=storage)
        job = service.start_paper_process(PaperProcessRequest(paper_id="p1"))
        assert job.status == JobStatus.QUEUED
        assert job.workflow_type == WorkflowType.PAPER_PROCESS

    def test_start_analysis_creates_queued_job(self):
        storage = WorkflowStorage()
        service = OrchestrationService(storage=storage)
        job = service.start_analysis(
            AnalysisWorkflowRequest(paper_id="p1", analysis_type="qa")
        )
        assert job.workflow_type == WorkflowType.ANALYSIS

    def test_sync_runner_invoked_when_no_schedule(self):
        storage = WorkflowStorage()
        service = OrchestrationService(storage=storage)

        captured: list[str] = []

        def runner(job_id: str) -> None:
            captured.append(job_id)

        service.set_paper_process_runner(runner)
        job = service.start_paper_process(PaperProcessRequest(paper_id="p1"))
        assert captured == [job.job_id]

    def test_scheduled_runner_deferred(self):
        storage = WorkflowStorage()
        service = OrchestrationService(storage=storage)

        scheduled: list = []

        def schedule(fn, job_id):
            scheduled.append((fn, job_id))

        called: list[str] = []

        def runner(job_id: str) -> None:
            called.append(job_id)

        service.set_paper_process_runner(runner)
        job = service.start_paper_process(
            PaperProcessRequest(paper_id="p1"), schedule=schedule
        )

        # Runner should NOT have been called yet.
        assert called == []
        assert len(scheduled) == 1
        assert scheduled[0][1] == job.job_id

        # Simulate BackgroundTasks executing later.
        fn, jid = scheduled[0]
        fn(jid)
        assert called == [job.job_id]

    def test_runner_exception_marks_failed_sync_mode(self):
        storage = WorkflowStorage()
        service = OrchestrationService(storage=storage)

        def bad_runner(job_id: str) -> None:
            raise RuntimeError("boom")

        service.set_paper_process_runner(bad_runner)
        job = service.start_paper_process(PaperProcessRequest(paper_id="p1"))

        loaded = service.get_job(job.job_id)
        assert loaded.status == JobStatus.FAILED
        assert "boom" in (loaded.error_message or "")

    def test_no_runner_configured_keeps_queued(self):
        storage = WorkflowStorage()
        service = OrchestrationService(storage=storage)
        job = service.start_paper_process(PaperProcessRequest(paper_id="p1"))
        loaded = service.get_job(job.job_id)
        assert loaded.status == JobStatus.QUEUED

    def test_list_jobs_returns_wrapper(self):
        storage = WorkflowStorage()
        service = OrchestrationService(storage=storage)
        service.start_paper_process(PaperProcessRequest(paper_id="p1"))
        service.start_analysis(
            AnalysisWorkflowRequest(paper_id="p2", analysis_type="qa")
        )

        resp = service.list_jobs()
        assert resp.total == 2
        assert len(resp.jobs) == 2
