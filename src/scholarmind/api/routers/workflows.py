"""Workflows router for orchestration endpoints."""

# ruff: noqa: B008

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from scholarmind.orchestration.schemas import (
    AnalysisWorkflowRequest,
    JobListResponse,
    JobResponse,
    JobStatus,
    PaperProcessRequest,
    WorkflowType,
)

router = APIRouter(prefix="/workflows", tags=["workflows"])


def _get_orchestration_service():
    """Placeholder, overridden by dependency injection."""
    raise NotImplementedError  # pragma: no cover


# ── Start endpoints ────────────────────────────────────────


@router.post("/process/{paper_id}", response_model=JobResponse, status_code=202)
def start_paper_process(
    paper_id: str,
    background_tasks: BackgroundTasks,
    service=Depends(_get_orchestration_service),
) -> JobResponse:
    """Start a paper-process workflow for the given paper.

    Runs parse -> index -> build_graph -> finalize in the background.
    Returns the created job in QUEUED state.
    """
    request = PaperProcessRequest(paper_id=paper_id)
    try:
        return service.start_paper_process(
            request,
            schedule=background_tasks.add_task,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/analysis", response_model=JobResponse, status_code=202)
def start_analysis(
    body: AnalysisWorkflowRequest,
    background_tasks: BackgroundTasks,
    service=Depends(_get_orchestration_service),
) -> JobResponse:
    """Start an analysis workflow.

    Dispatches to qa / summarize / summarize-section / explain-persian /
    generate-code based on analysis_type. Runs in the background.
    """
    try:
        return service.start_analysis(
            body,
            schedule=background_tasks.add_task,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── Read endpoints ─────────────────────────────────────────


@router.get("/jobs", response_model=JobListResponse)
def list_jobs(
    workflow_type: WorkflowType | None = Query(default=None),
    status: JobStatus | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    service=Depends(_get_orchestration_service),
) -> JobListResponse:
    """List workflow jobs, most recent first, with optional filters."""
    return service.list_jobs(
        workflow_type=workflow_type,
        status=status,
        limit=limit,
    )


@router.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(
    job_id: str,
    service=Depends(_get_orchestration_service),
) -> JobResponse:
    """Get the full state of a workflow job (polling-friendly)."""
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=404,
            detail=f"Workflow job not found: {job_id}",
        )
    return job


# ── SSE streaming endpoint ─────────────────────────────────


@router.get("/jobs/{job_id}/events")
async def stream_job_events(
    job_id: str,
    service=Depends(_get_orchestration_service),
) -> StreamingResponse:
    """Server-Sent Events stream of step events for a job.

    Emits one 'event: step' per new event, then a final 'event: done'
    when the job reaches COMPLETED or FAILED. Falls back to polling
    the DB every ~500ms; suitable for local-first, single-node use.
    """
    # Validate job exists up front so client gets a proper 404.
    if service.get_job(job_id) is None:
        raise HTTPException(
            status_code=404,
            detail=f"Workflow job not found: {job_id}",
        )

    async def event_generator():
        last_seq = -1
        # Hard safety cap to avoid infinite streams if something goes wrong.
        max_iterations = 60 * 10  # ~5 minutes at 0.5s per tick
        iterations = 0

        while iterations < max_iterations:
            iterations += 1

            events = service.get_events_after(job_id, after_sequence=last_seq)
            for evt in events:
                last_seq += 1
                payload = {
                    "step": evt.step.value,
                    "status": evt.status.value,
                    "message": evt.message,
                    "timestamp": evt.timestamp.isoformat(),
                    "sequence": last_seq,
                }
                yield f"event: step\ndata: {json.dumps(payload)}\n\n"

            job = service.get_job(job_id)
            if job is None:
                yield "event: done\ndata: {\"status\": \"missing\"}\n\n"
                return

            if job.status in (JobStatus.COMPLETED, JobStatus.FAILED):
                final_payload = {
                    "status": job.status.value,
                    "progress_percent": job.progress_percent,
                    "error_message": job.error_message,
                }
                yield f"event: done\ndata: {json.dumps(final_payload)}\n\n"
                return

            await asyncio.sleep(0.5)

        yield "event: done\ndata: {\"status\": \"timeout\"}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
    )
