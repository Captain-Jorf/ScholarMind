"""Unit tests for workflow storage layer."""

from __future__ import annotations

from scholarmind.orchestration.schemas import (
    JobStatus,
    StepStatus,
    WorkflowStep,
    WorkflowType,
)
from scholarmind.orchestration.storage import WorkflowStorage


class TestWorkflowStorage:
    def test_create_and_get(self):
        storage = WorkflowStorage()
        job = storage.create_job(
            job_id="j1",
            workflow_type=WorkflowType.PAPER_PROCESS,
            paper_id="p1",
            request_payload={"paper_id": "p1"},
        )
        assert job.status == JobStatus.QUEUED
        assert job.progress_percent == 0

        loaded = storage.get_job("j1")
        assert loaded is not None
        assert loaded.paper_id == "p1"

    def test_get_missing_returns_none(self):
        storage = WorkflowStorage()
        assert storage.get_job("nope") is None

    def test_mark_running_sets_started_at(self):
        storage = WorkflowStorage()
        storage.create_job("j2", WorkflowType.PAPER_PROCESS, "p1", {})
        storage.mark_running("j2", WorkflowStep.PARSE)

        job = storage.get_job("j2")
        assert job.status == JobStatus.RUNNING
        assert job.current_step == WorkflowStep.PARSE
        assert job.started_at is not None

    def test_update_progress_clamped(self):
        storage = WorkflowStorage()
        storage.create_job("j3", WorkflowType.PAPER_PROCESS, "p1", {})
        storage.update_progress("j3", WorkflowStep.INDEX, 250)

        job = storage.get_job("j3")
        assert job.progress_percent == 100

    def test_append_event_and_sequence(self):
        storage = WorkflowStorage()
        storage.create_job("j4", WorkflowType.PAPER_PROCESS, "p1", {})
        storage.append_event("j4", WorkflowStep.PARSE, StepStatus.RUNNING, "start")
        storage.append_event(
            "j4", WorkflowStep.PARSE, StepStatus.COMPLETED, "done"
        )

        events = storage.get_events_after("j4", after_sequence=-1)
        assert len(events) == 2
        assert events[0].message == "start"
        assert events[1].status == StepStatus.COMPLETED

        # after_sequence=0 skips the first event
        events_after = storage.get_events_after("j4", after_sequence=0)
        assert len(events_after) == 1
        assert events_after[0].message == "done"

    def test_mark_completed_persists_result(self):
        storage = WorkflowStorage()
        storage.create_job("j5", WorkflowType.PAPER_PROCESS, "p1", {})
        payload = {
            "paper_id": "p1",
            "parse_status": "completed",
            "index_status": "completed",
            "graph_status": "completed",
            "node_count": 3,
            "edge_count": 2,
            "artifact_refs": {},
            "final_message": "ok",
        }
        storage.mark_completed("j5", payload)

        job = storage.get_job("j5")
        assert job.status == JobStatus.COMPLETED
        assert job.progress_percent == 100
        assert job.result is not None
        assert job.result.node_count == 3

    def test_mark_failed_records_error(self):
        storage = WorkflowStorage()
        storage.create_job("j6", WorkflowType.ANALYSIS, "p1", {})
        storage.mark_failed("j6", "boom")

        job = storage.get_job("j6")
        assert job.status == JobStatus.FAILED
        assert job.error_message == "boom"
        assert job.completed_at is not None

    def test_list_jobs_filters(self):
        storage = WorkflowStorage()
        storage.create_job("a", WorkflowType.PAPER_PROCESS, "p1", {})
        storage.create_job("b", WorkflowType.ANALYSIS, "p2", {})
        storage.create_job("c", WorkflowType.ANALYSIS, "p3", {})
        storage.mark_failed("c", "err")

        all_jobs = storage.list_jobs()
        assert len(all_jobs) == 3

        only_analysis = storage.list_jobs(workflow_type=WorkflowType.ANALYSIS)
        assert len(only_analysis) == 2

        only_failed = storage.list_jobs(status=JobStatus.FAILED)
        assert len(only_failed) == 1
        assert only_failed[0].job_id == "c"
