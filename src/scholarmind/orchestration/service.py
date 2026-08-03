"""Orchestration service: job lifecycle + workflow dispatch."""

from __future__ import annotations

import uuid
from collections.abc import Callable

from loguru import logger

from scholarmind.orchestration.schemas import (
    AnalysisWorkflowRequest,
    JobListResponse,
    JobResponse,
    JobStatus,
    PaperProcessRequest,
    WorkflowType,
)
from scholarmind.orchestration.storage import WorkflowStorage


class OrchestrationService:
    """High-level orchestration API.

    Responsibilities:
    - create job rows in QUEUED state
    - dispatch execution to a workflow function (sync or via BackgroundTasks)
    - expose read APIs for job status, list, and event streaming
    """

    def __init__(
        self,
        storage: WorkflowStorage | None = None,
        paper_process_runner: Callable[[str], None] | None = None,
        analysis_runner: Callable[[str], None] | None = None,
    ) -> None:
        self._storage = storage or WorkflowStorage()
        # Runners are injected in Part 6 wiring; default to no-op for
        # unit tests that only exercise job lifecycle.
        self._paper_process_runner = paper_process_runner
        self._analysis_runner = analysis_runner

    # ── Setters for runners (used by dependency wiring) ──

    def set_paper_process_runner(self, runner: Callable[[str], None]) -> None:
        self._paper_process_runner = runner

    def set_analysis_runner(self, runner: Callable[[str], None]) -> None:
        self._analysis_runner = runner

    # ── Public API: start workflows ──────────────────────

    def start_paper_process(
        self,
        request: PaperProcessRequest,
        schedule: Callable[[Callable[[str], None], str], None] | None = None,
    ) -> JobResponse:
        """Create a paper-process job and schedule execution.

        Parameters
        ----------
        request : PaperProcessRequest
            The workflow request payload.
        schedule : callable, optional
            A scheduler that accepts (runner_fn, job_id). If not provided,
            the runner is invoked synchronously. FastAPI wiring will pass
            BackgroundTasks.add_task here.
        """
        job_id = self._new_job_id()
        job = self._storage.create_job(
            job_id=job_id,
            workflow_type=WorkflowType.PAPER_PROCESS,
            paper_id=request.paper_id,
            request_payload=request.model_dump(),
        )
        logger.info(
            "created paper-process job job_id={} paper_id={}",
            job_id,
            request.paper_id,
        )
        self._dispatch(job_id, self._paper_process_runner, schedule)
        return job

    def start_analysis(
        self,
        request: AnalysisWorkflowRequest,
        schedule: Callable[[Callable[[str], None], str], None] | None = None,
    ) -> JobResponse:
        """Create an analysis job and schedule execution."""
        job_id = self._new_job_id()
        job = self._storage.create_job(
            job_id=job_id,
            workflow_type=WorkflowType.ANALYSIS,
            paper_id=request.paper_id,
            request_payload=request.model_dump(),
        )
        logger.info(
            "created analysis job job_id={} paper_id={} type={}",
            job_id,
            request.paper_id,
            request.analysis_type,
        )
        self._dispatch(job_id, self._analysis_runner, schedule)
        return job

    # ── Public API: read state ──────────────────────────

    def get_job(self, job_id: str) -> JobResponse | None:
        """Return the current state of a job, or None if not found."""
        return self._storage.get_job(job_id)

    def list_jobs(
        self,
        workflow_type: WorkflowType | None = None,
        status: JobStatus | None = None,
        limit: int = 50,
    ) -> JobListResponse:
        """List jobs with optional filters, most recent first."""
        jobs = self._storage.list_jobs(
            workflow_type=workflow_type,
            status=status,
            limit=limit,
        )
        return JobListResponse(jobs=jobs, total=len(jobs))

    def get_events_after(self, job_id: str, after_sequence: int = -1):
        """Fetch step events for SSE streaming."""
        return self._storage.get_events_after(job_id, after_sequence=after_sequence)

    # ── Internals ───────────────────────────────────────

    def _new_job_id(self) -> str:
        return uuid.uuid4().hex[:16]

    def _dispatch(
        self,
        job_id: str,
        runner: Callable[[str], None] | None,
        schedule: Callable[[Callable[[str], None], str], None] | None,
    ) -> None:
        """Route execution to the runner, either synchronously or via schedule."""
        if runner is None:
            logger.warning(
                "no runner configured for job_id={}; job remains QUEUED",
                job_id,
            )
            return

        if schedule is not None:
            schedule(runner, job_id)
            return

        # Synchronous fallback (used in unit tests without BackgroundTasks).
        try:
            runner(job_id)
        except Exception as exc:  # noqa: BLE001
            logger.exception("runner failed for job_id={}: {}", job_id, exc)
            self._storage.mark_failed(job_id, str(exc))
