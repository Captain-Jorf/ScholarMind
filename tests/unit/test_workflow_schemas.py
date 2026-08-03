"""Unit tests for orchestration schemas."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from scholarmind.orchestration.schemas import (
    AnalysisResult,
    AnalysisWorkflowRequest,
    ArtifactRefs,
    JobResponse,
    JobStatus,
    PaperProcessRequest,
    PaperProcessResult,
    StepEvent,
    StepStatus,
    WorkflowStep,
    WorkflowType,
)


class TestPaperProcessRequest:
    def test_valid(self):
        req = PaperProcessRequest(paper_id="paper-001")
        assert req.paper_id == "paper-001"

    def test_missing_paper_id(self):
        with pytest.raises(ValidationError):
            PaperProcessRequest()


class TestAnalysisWorkflowRequest:
    def test_defaults(self):
        req = AnalysisWorkflowRequest(paper_id="p1", analysis_type="qa")
        assert req.retrieval_mode == "HYBRID"
        assert req.top_k == 5
        assert req.query == ""

    def test_retrieval_mode_normalized_uppercase(self):
        req = AnalysisWorkflowRequest(
            paper_id="p1", analysis_type="qa", retrieval_mode="hybrid_graph"
        )
        assert req.retrieval_mode == "HYBRID_GRAPH"

    def test_retrieval_mode_invalid(self):
        with pytest.raises(ValidationError):
            AnalysisWorkflowRequest(
                paper_id="p1", analysis_type="qa", retrieval_mode="bogus"
            )

    def test_analysis_type_normalized_lowercase(self):
        req = AnalysisWorkflowRequest(paper_id="p1", analysis_type="QA")
        assert req.analysis_type == "qa"

    def test_analysis_type_invalid(self):
        with pytest.raises(ValidationError):
            AnalysisWorkflowRequest(paper_id="p1", analysis_type="unknown")

    def test_all_analysis_types_accepted(self):
        for atype in [
            "qa",
            "summarize",
            "summarize-section",
            "explain-persian",
            "generate-code",
        ]:
            req = AnalysisWorkflowRequest(paper_id="p1", analysis_type=atype)
            assert req.analysis_type == atype


class TestStepEvent:
    def test_defaults(self):
        evt = StepEvent(step=WorkflowStep.PARSE, status=StepStatus.RUNNING)
        assert evt.message == ""
        assert evt.timestamp is not None


class TestResultPayloads:
    def test_paper_process_result_defaults(self):
        r = PaperProcessResult(paper_id="p1")
        assert r.parse_status == StepStatus.PENDING
        assert r.node_count == 0
        assert isinstance(r.artifact_refs, ArtifactRefs)

    def test_analysis_result_defaults(self):
        r = AnalysisResult(paper_id="p1")
        assert r.citation_count == 0
        assert r.top_k == 5


class TestJobResponse:
    def test_minimal_job(self):
        job = JobResponse(
            job_id="j1",
            workflow_type=WorkflowType.PAPER_PROCESS,
            paper_id="p1",
            status=JobStatus.QUEUED,
        )
        assert job.progress_percent == 0
        assert job.steps == []
        assert job.result is None

    def test_progress_bounds(self):
        with pytest.raises(ValidationError):
            JobResponse(
                job_id="j1",
                workflow_type=WorkflowType.ANALYSIS,
                paper_id="p1",
                status=JobStatus.RUNNING,
                progress_percent=150,
            )
