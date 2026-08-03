"""Unit tests for workflow ORM models."""

from __future__ import annotations

from scholarmind.ingestion.storage.db import get_session_factory
from scholarmind.orchestration.models import WorkflowJobEventORM, WorkflowJobORM


class TestWorkflowJobORM:
    def test_insert_and_read(self):
        factory = get_session_factory()
        with factory() as session:
            job = WorkflowJobORM(
                id="job-001",
                workflow_type="paper_process",
                paper_id="paper-001",
                status="queued",
                progress_percent=0,
                request_json="{}",
            )
            session.add(job)
            session.commit()

        with factory() as session:
            loaded = session.get(WorkflowJobORM, "job-001")
            assert loaded is not None
            assert loaded.workflow_type == "paper_process"
            assert loaded.status == "queued"

    def test_event_cascade_delete(self):
        factory = get_session_factory()
        with factory() as session:
            job = WorkflowJobORM(
                id="job-002",
                workflow_type="analysis",
                paper_id="paper-002",
                status="running",
                request_json="{}",
            )
            session.add(job)
            session.flush()
            session.add(
                WorkflowJobEventORM(
                    job_id="job-002",
                    sequence=0,
                    step="parse",
                    status="running",
                    message="starting",
                )
            )
            session.commit()

        with factory() as session:
            job = session.get(WorkflowJobORM, "job-002")
            assert len(job.events) == 1
            session.delete(job)
            session.commit()

        with factory() as session:
            remaining = (
                session.query(WorkflowJobEventORM)
                .filter_by(job_id="job-002")
                .all()
            )
            assert remaining == []
