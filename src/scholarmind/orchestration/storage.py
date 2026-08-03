"""Storage layer for workflow jobs and events."""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from scholarmind.ingestion.storage.db import get_session_factory
from scholarmind.orchestration.models import WorkflowJobEventORM, WorkflowJobORM
from scholarmind.orchestration.schemas import (
    AnalysisResult,
    JobResponse,
    JobStatus,
    PaperProcessResult,
    StepEvent,
    StepStatus,
    WorkflowStep,
    WorkflowType,
)


class WorkflowStorage:
    """Persistence layer for workflow jobs."""

    def __init__(self, session_factory=None) -> None:
        self._session_factory = session_factory or get_session_factory()

    # ── Create ─────────────────────────────────────────────

    def create_job(
        self,
        job_id: str,
        workflow_type: WorkflowType,
        paper_id: str,
        request_payload: dict,
    ) -> JobResponse:
        """Insert a new job row in the QUEUED state."""
        now = datetime.utcnow()
        with self._session_factory() as session:
            job = WorkflowJobORM(
                id=job_id,
                workflow_type=workflow_type.value,
                paper_id=paper_id,
                status=JobStatus.QUEUED.value,
                current_step=None,
                progress_percent=0,
                request_json=json.dumps(request_payload),
                result_json=None,
                error_message=None,
                started_at=None,
                updated_at=now,
                completed_at=None,
                created_at=now,
            )
            session.add(job)
            session.commit()
            session.refresh(job)
            return self._to_response(job, events=[])

    # ── Update ─────────────────────────────────────────────

    def mark_running(self, job_id: str, current_step: WorkflowStep) -> None:
        """Mark job as running and set the current step."""
        now = datetime.utcnow()
        with self._session_factory() as session:
            job = self._require(session, job_id)
            if job.started_at is None:
                job.started_at = now
            job.status = JobStatus.RUNNING.value
            job.current_step = current_step.value
            job.updated_at = now
            session.commit()

    def update_progress(
        self,
        job_id: str,
        current_step: WorkflowStep,
        progress_percent: int,
    ) -> None:
        """Update progress percentage and current step."""
        now = datetime.utcnow()
        with self._session_factory() as session:
            job = self._require(session, job_id)
            job.current_step = current_step.value
            job.progress_percent = max(0, min(100, progress_percent))
            job.updated_at = now
            session.commit()

    def append_event(
        self,
        job_id: str,
        step: WorkflowStep,
        status: StepStatus,
        message: str = "",
    ) -> StepEvent:
        """Append a step event to the job's event log."""
        now = datetime.utcnow()
        with self._session_factory() as session:
            job = self._require(session, job_id)
            next_sequence = len(job.events)
            event = WorkflowJobEventORM(
                job_id=job_id,
                sequence=next_sequence,
                step=step.value,
                status=status.value,
                message=message,
                timestamp=now,
            )
            session.add(event)
            job.updated_at = now
            session.commit()
            return StepEvent(
                step=step,
                status=status,
                message=message,
                timestamp=now,
            )

    def mark_completed(self, job_id: str, result: dict) -> None:
        """Mark job as completed and persist the result payload."""
        now = datetime.utcnow()
        with self._session_factory() as session:
            job = self._require(session, job_id)
            job.status = JobStatus.COMPLETED.value
            job.progress_percent = 100
            job.current_step = None
            job.result_json = json.dumps(result)
            job.completed_at = now
            job.updated_at = now
            session.commit()

    def mark_failed(self, job_id: str, error_message: str) -> None:
        """Mark job as failed and record the error."""
        now = datetime.utcnow()
        with self._session_factory() as session:
            job = self._require(session, job_id)
            job.status = JobStatus.FAILED.value
            job.error_message = error_message
            job.completed_at = now
            job.updated_at = now
            session.commit()

    # ── Read ───────────────────────────────────────────────

    def get_job(self, job_id: str) -> JobResponse | None:
        """Retrieve a job by id, or None if not found."""
        with self._session_factory() as session:
            job = session.get(WorkflowJobORM, job_id)
            if job is None:
                return None
            events = list(job.events)
            return self._to_response(job, events=events)

    def list_jobs(
        self,
        workflow_type: WorkflowType | None = None,
        status: JobStatus | None = None,
        limit: int = 50,
    ) -> list[JobResponse]:
        """List jobs, most recent first, with optional filters."""
        with self._session_factory() as session:
            stmt = select(WorkflowJobORM).order_by(
                WorkflowJobORM.created_at.desc()
            )
            if workflow_type is not None:
                stmt = stmt.where(WorkflowJobORM.workflow_type == workflow_type.value)
            if status is not None:
                stmt = stmt.where(WorkflowJobORM.status == status.value)
            stmt = stmt.limit(limit)

            jobs = list(session.execute(stmt).scalars())
            return [self._to_response(j, events=list(j.events)) for j in jobs]

    def get_events_after(
        self,
        job_id: str,
        after_sequence: int = -1,
    ) -> list[StepEvent]:
        """Fetch events strictly after a given sequence number, for SSE streaming."""
        with self._session_factory() as session:
            stmt = (
                select(WorkflowJobEventORM)
                .where(WorkflowJobEventORM.job_id == job_id)
                .where(WorkflowJobEventORM.sequence > after_sequence)
                .order_by(WorkflowJobEventORM.sequence.asc())
            )
            rows = list(session.execute(stmt).scalars())
            return [self._event_to_schema(e) for e in rows]

    # ── Internal helpers ───────────────────────────────────

    def _require(self, session: Session, job_id: str) -> WorkflowJobORM:
        job = session.get(WorkflowJobORM, job_id)
        if job is None:
            raise KeyError(f"Workflow job not found: {job_id}")
        return job

    def _event_to_schema(self, e: WorkflowJobEventORM) -> StepEvent:
        return StepEvent(
            step=WorkflowStep(e.step),
            status=StepStatus(e.status),
            message=e.message,
            timestamp=e.timestamp,
        )

    def _to_response(
        self,
        job: WorkflowJobORM,
        events: list[WorkflowJobEventORM],
    ) -> JobResponse:
        wf_type = WorkflowType(job.workflow_type)
        step_events = [self._event_to_schema(e) for e in events]

        current_step = None
        if job.current_step:
            current_step = WorkflowStep(job.current_step)

        result_obj = None
        if job.result_json:
            raw = json.loads(job.result_json)
            if wf_type == WorkflowType.PAPER_PROCESS:
                result_obj = PaperProcessResult(**raw)
            elif wf_type == WorkflowType.ANALYSIS:
                result_obj = AnalysisResult(**raw)

        return JobResponse(
            job_id=job.id,
            workflow_type=wf_type,
            paper_id=job.paper_id,
            status=JobStatus(job.status),
            current_step=current_step,
            progress_percent=job.progress_percent,
            steps=step_events,
            result=result_obj,
            error_message=job.error_message,
            started_at=job.started_at,
            updated_at=job.updated_at,
            completed_at=job.completed_at,
        )
